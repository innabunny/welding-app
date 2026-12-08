import json
from decimal import Decimal

from rest_framework import serializers
from django.db import transaction

from apps.equipment.models import Equipment, SpeedUnit
from apps.materials.models import FillerMaterial, GasFlux
from apps.methods.models import WeldingMethod
from apps.technology.models import Operation, JointGeometry, SeamSpec
from apps.technology.serializers import JointGeometrySerializer
from apps.technology.geometry import PARAMETER_LABELS, finished_parameters, section_svg
from apps.technology.geometry_service import gas_category, legacy_card_fields, seam_context

from .models import WeldingCard, WeldPass


class WeldPassSerializer(serializers.ModelSerializer):
    """Проход — план режима.

    speed_min/max не принимаются с фронта: их считает save() модели
    из введённой скорости, единицы установки и диаметра шва.
    Если разрешить их писать, придёт одно значение, а сохранится
    пересчитанное, и никто не поймёт почему.
    """

    speed_unit_id = serializers.PrimaryKeyRelatedField(
        source="speed_unit", queryset=SpeedUnit.objects.all(),
        required=False, allow_null=True,
    )
    speed_unit_name = serializers.CharField(
        source="speed_unit.name", read_only=True, default="",
    )
    filler_id = serializers.PrimaryKeyRelatedField(
        source="filler", queryset=FillerMaterial.objects.all(),
        required=False, allow_null=True,
    )

    class Meta:
        model = WeldPass
        fields = [
            "id", "no",
            "current_min", "current_max",
            "voltage_min", "voltage_max",
            "speed_unit_id", "speed_unit_name",
            "speed_raw_min", "speed_raw_max",
            "speed_min", "speed_max", "speed_required",
            "wire_speed_min", "wire_speed_max",
            "gas_flow_min", "gas_flow_max",
            "backing_flow_min", "backing_flow_max",
            "plasma_flow_min", "plasma_flow_max",
            "filler_id", "filler_text", "filler_diameter",
            "pulse_current", "pulse_time", "pause_current", "pause_time",
            "beam_current",
            "extra",
        ]
        read_only_fields = ["speed_min", "speed_max", "filler_text"]

    def validate(self, attrs):
        """«От» не должно быть больше «до» — иначе статистика режимов
        поедет молча."""
        pairs = [
            ("current_min", "current_max", "ток"),
            ("voltage_min", "voltage_max", "напряжение"),
            ("speed_raw_min", "speed_raw_max", "скорость"),
            ("wire_speed_min", "wire_speed_max", "подача проволоки"),
            ("gas_flow_min", "gas_flow_max", "расход защитного газа"),
            ("backing_flow_min", "backing_flow_max", "расход газа на поддув"),
            ("plasma_flow_min", "plasma_flow_max", "расход плазмообразующего"),
        ]
        for lo, hi, label in pairs:
            a, b = attrs.get(lo), attrs.get(hi)
            if a is not None and b is not None and a > b:
                raise serializers.ValidationError(
                    {hi: f"Значение «до» меньше «от» ({label})"}
                )
        return attrs


class WeldingCardSerializer(serializers.ModelSerializer):
    """Полная карта со вложенными проходами — для формы технолога.

    Деталь, номер операции, шов и его материалы НЕ хранятся в карте:
    они достаются по цепочке operation → part / seam и отдаются
    только на чтение.
    """

    passes = WeldPassSerializer(many=True, required=False)

    operation_id = serializers.PrimaryKeyRelatedField(
        source="operation", queryset=Operation.objects.all(),
    )
    # всё, что ниже, приходит по цепочке и на фронт уходит только для показа
    operation_number = serializers.CharField(
        source="operation.number", read_only=True,
    )
    part_number = serializers.CharField(
        source="operation.part.number", read_only=True,
    )
    part_name = serializers.CharField(
        source="operation.part.name", read_only=True,
    )
    seam_number = serializers.CharField(
        source="operation.seam.number", read_only=True,
    )
    seam_thickness_1 = serializers.DecimalField(
        source="seam.thickness_1", max_digits=7, decimal_places=2, read_only=True,
    )
    seam_thickness_2 = serializers.DecimalField(
        source="seam.thickness_2", max_digits=7, decimal_places=2, read_only=True,
    )
    seam_type = serializers.CharField(
        source="operation.seam.seam_type", read_only=True, default="",
    )
    seam_diameter = serializers.DecimalField(
        source="operation.seam.seam_diameter",
        max_digits=9, decimal_places=2, read_only=True,
    )
    material_1_marka = serializers.CharField(
        source="operation.seam.material_1.marka", read_only=True, default="",
    )
    material_2_marka = serializers.CharField(
        source="operation.seam.material_2.marka", read_only=True, default="",
    )

    method_id = serializers.PrimaryKeyRelatedField(
        source="method", queryset=WeldingMethod.objects.all(),
    )
    method_name = serializers.CharField(source="method.name", read_only=True)
    method_process = serializers.CharField(source="method.process", read_only=True)
    method_tpl_key = serializers.CharField(
        source="method.tpl_key", read_only=True, default="",
    )

    equipment_id = serializers.PrimaryKeyRelatedField(
        source="equipment", queryset=Equipment.objects.all(),
        required=False, allow_null=True,
    )
    equipment_name = serializers.CharField(
        source="equipment.name", read_only=True, default="",
    )

    tungsten_id = serializers.PrimaryKeyRelatedField(
        source="tungsten",
        queryset=FillerMaterial.objects.filter(kind="вольфрам"),
        required=False, allow_null=True,
    )
    filler_id = serializers.PrimaryKeyRelatedField(
        source="filler", queryset=FillerMaterial.objects.all(),
        required=False, allow_null=True,
    )
    shield_gas_id = serializers.PrimaryKeyRelatedField(
        source="shield_gas", queryset=GasFlux.objects.filter(kind="gas"),
        required=False, allow_null=True,
    )
    backing_gas_id = serializers.PrimaryKeyRelatedField(
        source="backing_gas", queryset=GasFlux.objects.filter(kind="gas"),
        required=False, allow_null=True,
    )
    plasma_gas_id = serializers.PrimaryKeyRelatedField(
        source="plasma_gas", queryset=GasFlux.objects.filter(kind="gas"),
        required=False, allow_null=True,
    )
    flux_id = serializers.PrimaryKeyRelatedField(
        source="flux", queryset=GasFlux.objects.filter(kind="flux"),
        required=False, allow_null=True,
    )

    geometry_id = serializers.PrimaryKeyRelatedField(
        source="geometry", queryset=JointGeometry.objects.all(), required=False, allow_null=True,
    )
    geometry = JointGeometrySerializer(read_only=True)
    groove_svg = serializers.SerializerMethodField()

    def get_groove_svg(self, obj):
        return section_svg(obj.geometry.section) if obj.geometry_id else obj.groove_svg

    geometry_input = serializers.DictField(write_only=True, required=False, allow_null=True)

    designation = serializers.ReadOnlyField()

    class Meta:
        model = WeldingCard
        fields = [
            "id", "card_no", "revision",
            # к чему относится — только чтение, кроме самой связи
            "operation_id", "operation_number",
            "part_number", "part_name",
            "seam_number", "seam_thickness_1", "seam_thickness_2", "seam_type", "seam_diameter",
            "material_1_marka", "material_2_marka",
            # технология
            "method_id", "method_name", "method_process", "method_tpl_key",
            "designation",
            "equipment_id", "equipment_name",
            "welding_mode",
            # сварочные материалы
            "tungsten_id", "tungsten_text",
            "filler_id", "filler_text",
            "shield_gas_id", "shield_gas_text",
            "backing_gas_id", "backing_gas_text",
            "plasma_gas_id", "plasma_gas_text",
            "flux_id", "flux_text",
            "plasma_nozzle_d",
            # условия и разделка
            "heat_treatment", "geometry_id", "geometry", "geometry_input",
            "groove_type", "groove_angle", "groove_gap", "groove_root",
            "groove_cap", "groove_root_cap", "groove_width", "groove_svg",
            "extra",
            "passes",
            # служебное
            "is_released", "is_archived",
            "author_name", "created_at", "updated_at",
        ]
        validators = []
        read_only_fields = [
            "revision", "is_archived",
            "groove_type", "groove_angle", "groove_gap", "groove_root",
            "groove_cap", "groove_root_cap", "groove_width", "groove_svg",
            "tungsten_text", "filler_text", "shield_gas_text",
            "backing_gas_text", "plasma_gas_text", "flux_text",
            "author_name", "created_at", "updated_at",
        ]

    def validate(self, attrs):
        """Импульсный режим — только на установке, которая его умеет."""
        equipment = attrs.get("equipment", getattr(self.instance, "equipment", None))
        mode = attrs.get("welding_mode", getattr(self.instance, "welding_mode", ""))
        if mode == "импульсный" and equipment and not equipment.has_pulse:
            raise serializers.ValidationError(
                {"welding_mode": f"У установки «{equipment.name}» нет импульсного режима"}
            )
        numbers = [p.get("no") for p in attrs.get("passes", [])]
        if len(numbers) != len(set(numbers)) or any(n is None or n < 1 for n in numbers):
            raise serializers.ValidationError({"passes": "Номера проходов должны быть положительными и уникальными."})
        if attrs.get("is_released"):
            if "passes" in attrs:
                has_passes = bool(numbers)
            else:
                has_passes = bool(self.instance and self.instance.passes.exists())
            if not has_passes:
                raise serializers.ValidationError({"passes": "Для выпуска карты нужен хотя бы один проход."})
        return attrs

    @staticmethod
    def _bind_geometry(data, operation, instance=None):
        seam = SeamSpec.objects.select_for_update().get(pk=operation.seam_id)
        geometry_input = data.pop('geometry_input', None)
        if geometry_input is not None:
            if data.get('geometry') is not None:
                raise serializers.ValidationError({'geometry_input': 'Выберите готовую геометрию или задайте новую'})
            serializer = JointGeometrySerializer(data={**geometry_input, 'seam_id': operation.seam_id})
            try:
                serializer.is_valid(raise_exception=True)
                data['geometry'] = serializer.save()
            except serializers.ValidationError as exc:
                detail = exc.detail
                if isinstance(detail, dict):
                    detail = next(iter(detail.values()), 'Некорректная геометрия')
                raise serializers.ValidationError({'geometry_input': detail}) from exc
        geometry = data.get('geometry', getattr(instance, 'geometry', None))
        if geometry is None:
            if instance and instance.geometry_id:
                data.update(groove_type='', groove_angle=None, groove_gap=None, groove_root=None,
                            groove_cap=None, groove_root_cap=None, groove_width=None, groove_svg='')
            return
        if geometry.seam_id != operation.seam_id:
            raise serializers.ValidationError({'geometry_id': 'Геометрия относится к другому соединению'})
        if any(geometry.context.get(k) != v for k,v in seam_context(seam).items()):
            raise serializers.ValidationError({'geometry_id': 'Исходные данные шва изменились. Создайте новую геометрию.'})
        if data.get('is_released'):
            keys = finished_parameters(geometry.shape)
            missing = [PARAMETER_LABELS[key][0].lower() for key in keys if geometry.parameters.get(key) is None]
            if missing:
                raise serializers.ValidationError({'geometry_id': 'Для выпуска заполните размеры готового шва: ' + ', '.join(missing)})
        if geometry.rule_id:
            process = geometry.context['normative']['process']
            method = data.get('method', getattr(instance, 'method', None))
            if method is None or method.process != ('tig' if process in ('ИН','ИНп') else 'mig'):
                raise serializers.ValidationError({'geometry_id': 'Категория способа сварки не соответствует правилу ГОСТ'})
            passes = data.get('passes')
            has_filler = bool(data.get('filler', getattr(instance,'filler',None)))
            if passes is not None:
                has_filler |= any(bool(p.get('filler')) for p in passes)
            elif instance:
                has_filler |= instance.passes.filter(filler__isnull=False).exists()
            releasing = data.get('is_released', False)
            if (process == 'ИН' and has_filler) or (releasing and process in ('ИНп','ИП','УП') and not has_filler):
                raise serializers.ValidationError({'geometry_id': 'Наличие присадки не соответствует правилу ГОСТ'})
            gas = data.get('shield_gas', getattr(instance, 'shield_gas', None))
            category = gas_category(gas)
            if (gas or releasing) and category != ('co2' if process == 'УП' else 'inert'):
                raise serializers.ValidationError({'geometry_id': 'Категория защитного газа не подтверждена для правила ГОСТ. Используйте подтверждённый газ или нестандартное соединение.'})
        # Проекция для прежних потребителей до удаления старых полей.
        data.update(legacy_card_fields(geometry))

    @transaction.atomic
    def create(self, validated_data):
        operation = validated_data["operation"]
        Operation.objects.select_for_update().get(pk=operation.pk)
        if WeldingCard.objects.filter(operation=operation).exists():
            raise serializers.ValidationError({"operation_id": "Карта уже существует. Создайте новую редакцию."})
        self._bind_geometry(validated_data, operation)
        passes_data = validated_data.pop("passes", [])
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["author"] = request.user
        card = WeldingCard.objects.create(revision=1, **validated_data)
        self._save_passes(card, passes_data)
        return card

    @transaction.atomic
    def update(self, instance, validated_data):
        Operation.objects.select_for_update().get(pk=instance.operation_id)
        instance = WeldingCard.objects.get(pk=instance.pk)
        if instance.is_locked or instance.runs.exists() or instance.passes.filter(runs__isnull=False).exists():
            raise serializers.ValidationError("Карта зафиксирована. Создайте новую редакцию.")
        if validated_data.get("operation", instance.operation).pk != instance.operation_id:
            raise serializers.ValidationError({"operation_id": "Операцию существующей карты менять нельзя."})
        if instance.revision > 1 and validated_data.get("card_no", instance.card_no) != instance.card_no:
            raise serializers.ValidationError({"card_no": "Номер карты в новой редакции менять нельзя."})

        self._bind_geometry(validated_data, instance.operation, instance)
        passes_data = validated_data.pop("passes", None)
        for attr, value in validated_data.items():
            if attr in ("tungsten", "filler", "shield_gas", "backing_gas", "plasma_gas", "flux") and getattr(instance, attr + "_id") != (value.pk if value else None):
                setattr(instance, attr + "_text", "")
            setattr(instance, attr, value)
        if instance.is_released:
            WeldingCard.objects.filter(operation_id=instance.operation_id, is_released=True, is_archived=False).exclude(pk=instance.pk).update(is_archived=True)
        instance.save()
        if passes_data is not None:
            instance.passes.all().delete()
            self._save_passes(instance, passes_data)
        return instance

    @staticmethod
    def _save_passes(card, passes_data):
        """Создаём по одному, чтобы сработал save() модели: там
        считается скорость в м/ч и снимок присадки.
        bulk_create этот код НЕ вызывает."""
        for p in passes_data:
            p.pop("id", None)
            WeldPass(card=card, **p).save()


class WeldingCardListSerializer(serializers.ModelSerializer):
    """Короткий вид для списка и результатов поиска."""

    part_number = serializers.CharField(source="operation.part.number", read_only=True)
    part_name = serializers.CharField(source="operation.part.name", read_only=True)
    operation_number = serializers.CharField(source="operation.number", read_only=True)
    seam_number = serializers.CharField(source="operation.seam.number", read_only=True)
    seam_thickness_1 = serializers.DecimalField(
        source="seam.thickness_1", max_digits=7, decimal_places=2, read_only=True,
    )
    seam_thickness_2 = serializers.DecimalField(
        source="seam.thickness_2", max_digits=7, decimal_places=2, read_only=True,
    )
    material_1_marka = serializers.CharField(
        source="operation.seam.material_1.marka", read_only=True, default="",
    )
    material_2_marka = serializers.CharField(
        source="operation.seam.material_2.marka", read_only=True, default="",
    )
    method_name = serializers.CharField(source="method.name", read_only=True)
    equipment_name = serializers.CharField(
        source="equipment.name", read_only=True, default="",
    )
    passes_count = serializers.IntegerField(source="passes.count", read_only=True)

    class Meta:
        model = WeldingCard
        fields = [
            "id", "card_no", "revision",
            "part_number", "part_name", "operation_number",
            "seam_number", "seam_thickness_1", "seam_thickness_2",
            "material_1_marka", "material_2_marka",
            "method_name", "equipment_name",
            "passes_count", "is_released", "is_archived",
            "author_name", "created_at",
        ]


def revision_changes(previous, current, extra_labels):
    if previous is None:
        return []

    changes = []

    def display(value):
        if value is None or value == "":
            return "—"
        if isinstance(value, bool):
            return "Да" if value else "Нет"
        if isinstance(value, Decimal):
            return format(value.normalize(), "f").replace(".", ",")
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False, sort_keys=True)
        return str(value)

    def add(label, before, after, pass_no=None, field="", *, changed=None):
        if changed is None:
            changed = before != after
        if changed:
            changes.append({"label": label, "field": field, "pass_no": pass_no,
                            "before": display(before), "after": display(after)})

    def compare_extra(before, after, pass_no, path=""):
        if (isinstance(before, dict) and (isinstance(after, dict) or after is None)
                or isinstance(after, dict) and before is None):
            before, after = before or {}, after or {}
            for key in sorted(before.keys() | after.keys()):
                compare_extra(before.get(key), after.get(key), pass_no, f"{path}.{key}" if path else key)
            return
        label = extra_labels.get(path, path)
        add(label, before, after, pass_no, f"extra.{path}")

    def compare(before, after, pass_no=None):
        ignored = {"id", "card", "operation", "no", "revision", "is_released", "is_archived",
                   "author", "author_name", "created_at", "updated_at", "extra", "groove_svg"}
        for field in after._meta.concrete_fields:
            name = field.name
            if field.primary_key or name in ignored or name.endswith("_text"):
                continue
            label = "Заход валика на кромку, мм" if name == "groove_width" else str(field.verbose_name)
            if field.is_relation:
                def relation_value(obj):
                    key = getattr(obj, field.attname)
                    snapshot = getattr(obj, f"{name}_text", "")
                    related = getattr(obj, name) if key is not None and not snapshot else None
                    return (key, snapshot), snapshot or (str(related) if related is not None else None)
                old_key, old_text = relation_value(before)
                new_key, new_text = relation_value(after)
                add(label, old_text, new_text, pass_no, name, changed=old_key != new_key)
            else:
                add(label, getattr(before, name), getattr(after, name), pass_no, name)
        compare_extra(before.extra, after.extra, pass_no)

    compare(previous, current)
    if current.geometry_id != previous.geometry_id and current.geometry_id:
        labels = {key: label for key, (label, _) in PARAMETER_LABELS.items()}
        old = previous.geometry.parameters if previous.geometry_id else {}
        for key, label in labels.items():
            add(label, old.get(key), current.geometry.parameters.get(key), field=f'geometry.{key}')
    if not previous.geometry_id and not current.geometry_id and previous.groove_svg != current.groove_svg:
        add("Эскиз разделки", "Был сохранён" if previous.groove_svg else "—",
            "Обновлён" if current.groove_svg else "—", field="groove_svg", changed=True)
    old_passes = {p.no: p for p in previous.passes.all()}
    new_passes = {p.no: p for p in current.passes.all()}
    for no in sorted(old_passes.keys() | new_passes.keys()):
        if no not in old_passes:
            add("Проход", None, "Добавлен", no, "pass")
        elif no not in new_passes:
            add("Проход", "Был", "Удалён", no, "pass")
        else:
            compare(old_passes[no], new_passes[no], no)
    return changes
