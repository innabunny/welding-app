from django import forms
from django.contrib import admin
from django.utils.html import format_html

from apps.technology.models import Operation
from apps.weldingcards.models import WeldingCard

from .models import (
    ArcRun,
    Inspection,
    OperationRun,
    PartInstance,
    Weld,
    WeldingSession,
    WeldPassRun,
    NodeState,
    NodeOutage,
    Deviation,
    WeldDecision,
    CardTap,
)


class WeldInline(admin.TabularInline):
    model = Weld
    extra = 0
    fields = ("seam", "status")
    show_change_link = True


class WeldPassRunInline(admin.TabularInline):
    model = WeldPassRun
    extra = 0
    fields = ("no", "planned_pass", "started_at", "finished_at", "arc_time", "match_source")


class InspectionInline(admin.TabularInline):
    model = Inspection
    extra = 0
    fields = ("kind", "method", "specimen", "result", "report_no", "inspected_at")
    show_change_link = True


class OperationRunInline(admin.TabularInline):
    model = OperationRun
    extra = 0
    fields = ("operation", "card", "welder", "equipment", "status", "finished_at")
    show_change_link = True
    readonly_fields = ("operation", "card")

    def has_add_permission(self, request, obj=None):
        return False


class ArcRunInline(admin.TabularInline):
    model = ArcRun
    extra = 0
    fields = (
        "started_at", "finished_at",
        "current_avg", "current_min", "current_max",
        "voltage_avg", "pulse_freq", "telemetry_complete",
    )
    readonly_fields = fields  # пишет узел телеметрии, руками не правим


@admin.register(PartInstance)
class PartInstanceAdmin(admin.ModelAdmin):
    list_display = ("part", "serial_no", "kind", "witness_for", "created_at")
    list_filter = ("kind", "part")
    list_select_related = ("part", "witness_for")
    search_fields = ("serial_no", "part__number", "part__name")
    inlines = (WeldInline,)


@admin.register(Weld)
class WeldAdmin(admin.ModelAdmin):
    list_display = ("__str__", "status", "runs_count", "created_at")
    list_filter = ("status", "instance__part")
    list_select_related = ("instance", "instance__part", "seam")
    search_fields = ("instance__serial_no", "instance__part__number", "seam__number")
    inlines = (OperationRunInline,)

    @admin.display(description="Операций")
    def runs_count(self, obj):
        return obj.runs.count()


class OperationRunAdminForm(forms.ModelForm):
    class Meta:
        model = OperationRun
        fields = "__all__"

    def clean(self):
        data = super().clean()
        if self.instance.pk:
            return data
        operation = data.get("operation")
        card = data.get("card")
        weld = data.get("weld")
        if operation and card:
            Operation.objects.select_for_update().get(pk=operation.pk)
            if not WeldingCard.objects.filter(pk=card.pk, operation=operation, is_released=True, is_archived=False).exists():
                self.add_error("card", "Выберите действующую карту этой операции.")
        if operation and weld and weld.seam_id != operation.seam_id:
            self.add_error("operation", "Операция относится к другому шву.")
        return data


@admin.register(OperationRun)
class OperationRunAdmin(admin.ModelAdmin):
    form = OperationRunAdminForm

    def get_readonly_fields(self, request, obj=None):
        return ("weld", "operation", "card") if obj else ()

    list_display = (
        "__str__", "card", "welder", "equipment",
        "status", "shrinkage_display", "finished_at",
    )
    list_filter = ("status", "equipment", "welder")
    list_select_related = (
        "weld", "weld__instance", "operation", "card", "welder", "equipment",
    )
    inlines = (WeldPassRunInline, InspectionInline)

    @admin.display(description="Усадка, мм")
    def shrinkage_display(self, obj):
        value = obj.shrinkage
        return value if value is not None else "—"


@admin.register(Inspection)
class InspectionAdmin(admin.ModelAdmin):
    list_display = (
        "run", "kind", "method", "specimen",
        "result_badge", "report_no", "inspected_at",
    )
    list_filter = ("method", "result", "specimen", "kind")
    list_select_related = ("run", "run__weld", "run__weld__instance")
    search_fields = ("report_no", "conclusion")
    date_hierarchy = "inspected_at"
    readonly_fields = ("inspector_name",)

    @admin.display(description="Результат", ordering="result")
    def result_badge(self, obj):
        colors = {"годен": "#24785a", "исправление": "#a8701c", "брак": "#b34242"}
        return format_html(
            '<span style="color:{}">{}</span>',
            colors.get(obj.result, "#61727c"),
            obj.get_result_display(),
        )


@admin.register(WeldingSession)
class WeldingSessionAdmin(admin.ModelAdmin):
    list_display = (
        "started_at", "equipment", "welder_name",
        "mode", "operation_run", "arcs_count", "finished_at", "end_reason",
    )
    list_filter = ("mode", "equipment", "end_reason")
    list_select_related = ("equipment", "welder", "operation_run")
    search_fields = ("welder_name", "route_code_raw")
    date_hierarchy = "started_at"
    readonly_fields = ("welder_name", "route_code_raw", "end_reason", "authorization_uid")
    inlines = (ArcRunInline,)

    @admin.display(description="Участков дуги")
    def arcs_count(self, obj):
        return obj.arcs.count()

@admin.register(NodeState)
class NodeStateAdmin(admin.ModelAdmin):
    list_display = [
        "node_id", "equipment", "is_online", "last_seen_at",
        "queued", "ip", "firmware", "temperature",
    ]
    list_filter = ["is_online"]
    list_select_related = ["equipment"]
    # строки пишет приёмник; в админке их только смотрят,
    # кроме привязки к оборудованию
    readonly_fields = [
        "node_id", "last_seen_at", "last_status_at", "is_online",
        "queued", "ip", "firmware", "uptime_seconds", "free_bytes",
        "temperature", "reset_reason",
    ]
 
 
@admin.register(NodeOutage)
class NodeOutageAdmin(admin.ModelAdmin):
    list_display = ["node", "started_at", "finished_at", "kind"]
    list_filter = ["kind", "node"]
    date_hierarchy = "started_at"
    list_select_related = ["node"]        

@admin.register(Deviation)
class DeviationAdmin(admin.ModelAdmin):
    list_display = [
        "started_at", "parameter", "severity", "actual_value",
        "planned_min", "planned_max", "session", "reviewed",
    ]
    list_filter = ["parameter", "severity", "reviewed"]
    date_hierarchy = "started_at"
    list_select_related = ["session", "session__equipment"]
    # записи создаёт разбор телеметрии: в админке их только смотрят
    readonly_fields = [
        "session", "pass_run", "parameter", "severity",
        "planned_min", "planned_max", "actual_value", "deviation_percent",
        "started_at", "finished_at", "duration",
    ]
 
 
@admin.register(WeldDecision)
class WeldDecisionAdmin(admin.ModelAdmin):
    list_display = ["created_at", "result", "weld", "run", "author_name"]
    list_filter = ["result", "created_at"]
    list_select_related = ["session", "weld", "run", "author"]
    # отклонений на одно решение бывает много: выбор двумя списками
    # вместо многострочного поля
    filter_horizontal = ["deviations"]
    readonly_fields = ["author_name", "created_at"]


@admin.register(CardTap)
class CardTapAdmin(admin.ModelAdmin):
    """Журнал прикладываний карт. Записи создаёт приёмник; это журнал-
    доказательство, поэтому здесь их нельзя ни добавить, ни поправить,
    ни удалить — даже администратору."""

    list_display = [
        "tapped_at", "node_id", "equipment_name", "card_uid",
        "welder_name", "result", "reason", "node_seq",
    ]
    list_filter = ["accepted", "equipment", "tapped_at"]
    search_fields = ["card_uid", "welder_name", "node_id", "equipment_name"]
    date_hierarchy = "tapped_at"
    list_select_related = ["equipment", "welder"]

    @admin.display(description="Результат")
    def result(self, obj):
        if obj.accepted:
            return format_html('<span style="color:{}">{}</span>', "#24785a", "принята")
        return format_html('<b style="color:{}">{}</b>', "#b34242", "ОТКАЗ")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
