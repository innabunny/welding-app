from django.contrib import admin

from .models import JointTemplate, JointTemplateRule, Operation, Part, SeamSpec


class SeamInline(admin.TabularInline):
    model = SeamSpec
    extra = 0
    fields = ("number", "joint_type", "material_1", "material_2", "thickness_1", "thickness_2", "seam_type", "seam_diameter")
    show_change_link = True


class OperationInline(admin.TabularInline):
    model = Operation
    extra = 0
    fields = ("order", "number", "name", "seam", "required_controls")
    show_change_link = True


@admin.register(Part)
class PartAdmin(admin.ModelAdmin):
    list_display = ("number", "name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("number", "name")
    inlines = [SeamInline, OperationInline]


@admin.register(SeamSpec)
class SeamSpecAdmin(admin.ModelAdmin):
    list_display = ("part", "number", "joint_type", "material_1", "thickness_1", "seam_type")
    list_filter = ("seam_type",)
    search_fields = ("part__number", "number")
    list_select_related = ("part", "material_1")


@admin.register(Operation)
class OperationAdmin(admin.ModelAdmin):
    list_display = ("part", "number", "name", "seam", "order")
    search_fields = ("part__number", "number", "name")
    list_select_related = ("part", "seam")


class ReadOnlyNormativeAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(JointTemplate)
class JointTemplateAdmin(ReadOnlyNormativeAdmin):
    list_display = ('standard', 'designation', 'revision', 'joint_type', 'preparation', 'weld_character', 'source_tables', 'shape')
    list_filter = ('standard', 'joint_type', 'shape')
    search_fields = ('standard', 'designation')


@admin.register(JointTemplateRule)
class JointTemplateRuleAdmin(ReadOnlyNormativeAdmin):
    list_display = ('template', 'process', 'thickness_min', 'thickness_max', 'source_table')
    list_filter = ('template__standard', 'template', 'process', 'source_table')
    list_select_related = ('template',)
    search_fields = ('template__designation', 'template__standard')
