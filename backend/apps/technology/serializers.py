# Поля с суффиксом _id — записываемые: фронт присылает число.
# Поля без суффикса (number, name) — только чтение: они удобны
# для отображения, но приходят с сервера, а не с фронта.

from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from .models import JointTemplate, JointTemplateRule, JointGeometry, Operation, Part, SeamSpec
from .geometry import GeometryError, SUPPORTED_SHAPES, section_svg, suggested_parameters
from .geometry_service import create_geometry, prepare_geometry, validate_rule_context, resolved_rule_parameters
from apps.materials.models import Material


class SeamSpecSerializer(serializers.ModelSerializer):
    """Шов по чертежу."""

    part_id = serializers.PrimaryKeyRelatedField(
        source="part", queryset=Part.objects.all(),
    )
    part_number = serializers.CharField(source="part.number", read_only=True)

    material_1_id = serializers.PrimaryKeyRelatedField(
        source="material_1",  queryset=Material.objects.all(), required=False, allow_null=True,
    )
    material_1_marka = serializers.CharField(
        source="material_1.marka", read_only=True, default="",
    )
    material_2_id = serializers.PrimaryKeyRelatedField(
        source="material_2",  queryset=Material.objects.all(), required=False, allow_null=True,
    )
    material_2_marka = serializers.CharField(
        source="material_2.marka", read_only=True, default="",
    )

    # сколько операций проходит через этот шов: 1 — варится за раз,
    # 2 и больше — корень и заполнение разными картами
    operations_count = serializers.IntegerField(
        source="operations.count", read_only=True,
    )

    class Meta:
        model = SeamSpec
        fields = [
            "id",
            "part_id", "part_number",
            "number", "joint_type",
            "material_1_id", "material_1_marka",
            "material_2_id", "material_2_marka",
            "thickness_1", "thickness_2",
            "pos_1", "pos_2", "mass_1", "mass_2",
            "seam_type", "seam_diameter", "seam_length",
            "operations_count",
        ]
        # свой валидатор вместо автоматического — ради русского сообщения
        validators = [UniqueTogetherValidator(
            queryset=SeamSpec.objects.all(), fields=["part_id", "number"],
            message="У этой детали уже есть шов с таким номером",
        )]

    def validate(self, attrs):
        """Кольцевой шов без диаметра — сломанный пересчёт скорости
        в картах, которые на него сошлются."""
        seam_type = attrs.get("seam_type", getattr(self.instance, "seam_type", ""))
        diameter = attrs.get("seam_diameter", getattr(self.instance, "seam_diameter", None))
        if seam_type == "кольцевой" and not diameter:
            raise serializers.ValidationError(
                {"seam_diameter": "Для кольцевого шва нужен диаметр"}
            )
        if self.instance and self.instance.geometries.filter(cards__is_released=True).exists():
            immutable = {'part', 'joint_type', 'material_1', 'material_2', 'thickness_1', 'thickness_2',
                         'pos_1', 'pos_2', 'mass_1', 'mass_2', 'seam_type', 'seam_diameter', 'seam_length'}
            if any(key in attrs and attrs[key] != getattr(self.instance, key) for key in immutable):
                raise serializers.ValidationError('Исходные условия выпущенной геометрии зафиксированы. Создайте новый шов.')
        return attrs


class OperationSerializer(serializers.ModelSerializer):
    """Операция техпроцесса. Шов обязателен: по нему портал понимает,
    что именно варится в этой операции."""

    part_id = serializers.PrimaryKeyRelatedField(
        source="part", queryset=Part.objects.all(),
    )
    part_number = serializers.CharField(source="part.number", read_only=True)

    seam_id = serializers.PrimaryKeyRelatedField(
        source="seam", queryset=SeamSpec.objects.all(),
    )
    seam_number = serializers.CharField(source="seam.number", read_only=True)
    seam_thickness_1 = serializers.DecimalField(
        source="seam.thickness_1", max_digits=7, decimal_places=2, read_only=True,
    )
    seam_thickness_2 = serializers.DecimalField(
        source="seam.thickness_2", max_digits=7, decimal_places=2, read_only=True,
    )

    # есть ли уже техкарта на эту операцию — видно в списке,
    # чтобы технолог понимал, где дыра
    has_card = serializers.SerializerMethodField()
    # карта операции — чтобы из маршрута детали сразу перейти к ней
    card_id = serializers.SerializerMethodField()
    card_no = serializers.SerializerMethodField()
    card_is_released = serializers.SerializerMethodField()
    card_is_archived = serializers.SerializerMethodField()

    class Meta:
        model = Operation
        fields = [
            "id",
            "part_id", "part_number",
            "seam_id", "seam_number", "seam_thickness_1", "seam_thickness_2",
            "number", "name", "order",
            "required_controls",
            "has_card", "card_id", "card_no", "card_is_released", "card_is_archived",
        ]
        validators = [UniqueTogetherValidator(
            queryset=Operation.objects.all(), fields=["part_id", "number"],
            message="У этой детали уже есть операция с таким номером",
        )]

    def _display_card(self, obj):
        if not hasattr(obj, "_display_card"):
            obj._display_card = obj.display_card
        return obj._display_card

    def get_has_card(self, obj) -> bool:
        return self._display_card(obj) is not None

    def get_card_id(self, obj) -> int | None:
        card = self._display_card(obj)
        return card.pk if card else None

    def get_card_no(self, obj) -> str:
        card = self._display_card(obj)
        return card.card_no if card else ""

    def get_card_is_released(self, obj) -> bool:
        card = self._display_card(obj)
        return bool(card and card.is_released and not card.is_archived)

    def get_card_is_archived(self, obj) -> bool:
        card = self._display_card(obj)
        return bool(card and card.is_archived)

    def validate(self, attrs):
        """Шов должен принадлежать той же детали, что и операция.
        Иначе техпроцесс одной детали сошлётся на шов другой."""
        part = attrs.get("part") or getattr(self.instance, "part", None)
        seam = attrs.get("seam") or getattr(self.instance, "seam", None)
        if part and seam and seam.part_id != part.id:
            raise serializers.ValidationError(
                {"seam_id": "Шов принадлежит другой детали"}
            )
        if self.instance and self.instance.cards.filter(geometry__isnull=False, is_released=True).exists():
            if part.pk != self.instance.part_id or seam.pk != self.instance.seam_id:
                raise serializers.ValidationError('Операция связана с выпущенной геометрией.')
        return attrs


class PartSerializer(serializers.ModelSerializer):
    """Деталь со сводкой: сколько швов и операций заведено."""

    seams_count = serializers.IntegerField(source="seams.count", read_only=True)
    operations_count = serializers.IntegerField(
        source="operations.count", read_only=True,
    )

    class Meta:
        model = Part
        fields = [
            "id", "number", "name", "note", "is_active",
            "seams_count", "operations_count",
        ]


class PartDetailSerializer(PartSerializer):
    """Полная карточка детали: швы и операции вложенными списками.

    Отдаётся только при запросе одной детали — в списке это было бы
    лишними запросами к базе на каждую строку.
    """

    seams = SeamSpecSerializer(many=True, read_only=True)
    operations = OperationSerializer(many=True, read_only=True)

    class Meta(PartSerializer.Meta):
        fields = PartSerializer.Meta.fields + ["seams", "operations"]

class JointTemplateRuleSerializer(serializers.ModelSerializer):
    applicable = serializers.SerializerMethodField()
    shape = serializers.CharField(read_only=True)
    suggested_parameters = serializers.SerializerMethodField()
    parameters = serializers.SerializerMethodField()

    def get_parameters(self, obj):
        seam = self.context.get('seam')
        if seam is not None and self.get_applicable(obj):
            return resolved_rule_parameters(seam, obj)
        return obj.parameters

    def get_applicable(self, obj):
        seam = self.context.get('seam')
        if seam is None:
            return None
        try:
            validate_rule_context(seam, obj.shape, obj)
        except GeometryError:
            return False
        return True

    def get_suggested_parameters(self, obj):
        seam = self.context.get('seam')
        if not self.get_applicable(obj):
            return None
        try:
            return suggested_parameters(obj.shape, seam.thickness_1, seam.thickness_2, resolved_rule_parameters(seam, obj))
        except GeometryError:
            return None

    class Meta:
        model = JointTemplateRule
        fields = ['id', 'shape', 'process', 'thickness_min', 'thickness_max', 'source_table', 'parameters', 'applicable', 'suggested_parameters']


class JointTemplateSerializer(serializers.ModelSerializer):
    rules = JointTemplateRuleSerializer(many=True, read_only=True)

    class Meta:
        model = JointTemplate
        fields = ['id', 'standard', 'designation', 'revision', 'joint_type', 'shape', 'preparation', 'weld_character', 'source_tables', 'source_edition', 'rules']


class JointGeometrySerializer(serializers.ModelSerializer):
    svg = serializers.SerializerMethodField()

    def get_svg(self, obj):
        return section_svg(obj.section)

    seam_id = serializers.PrimaryKeyRelatedField(source='seam', queryset=SeamSpec.objects.all())
    rule_id = serializers.PrimaryKeyRelatedField(source='rule', queryset=JointTemplateRule.objects.select_related('template'), required=False, allow_null=True)
    variant = serializers.CharField(
        max_length=80, required=False, allow_blank=True, default='Основной',
        error_messages={
            'max_length': 'Название варианта геометрии: не более {max_length} символов.',
            'invalid': 'Название варианта геометрии должно быть строкой.',
            'null': 'Название варианта геометрии должно быть строкой или пустым.',
        },
    )
    shape = serializers.ChoiceField(choices=SUPPORTED_SHAPES, error_messages={
        'required': 'Выберите форму кромок.',
        'invalid_choice': 'Выберите поддерживаемую форму кромок.',
        'null': 'Выберите форму кромок.',
    })
    parameters = serializers.JSONField(required=False, allow_null=True, error_messages={
        'invalid': 'Некорректный формат размеров геометрии.',
    })

    def validate_variant(self, value):
        return value.strip() or 'Основной'

    class Meta:
        model = JointGeometry
        fields = ['id', 'seam_id', 'variant', 'revision', 'rule_id', 'shape', 'parameters', 'context', 'section', 'svg', 'created_at']
        read_only_fields = ['revision', 'context', 'section', 'svg', 'created_at']
        validators = []

    def preview(self):
        data = self.validated_data
        try:
            return prepare_geometry(data['seam'], data['shape'], data.get('parameters'), data.get('rule'))
        except GeometryError as exc:
            raise serializers.ValidationError({'parameters': str(exc)}) from exc

    def create(self, data):
        try:
            return create_geometry(data['seam'], data.get('variant', 'Основной'), data['shape'], data.get('parameters'), data.get('rule'))
        except GeometryError as exc:
            raise serializers.ValidationError({'parameters': str(exc)}) from exc
