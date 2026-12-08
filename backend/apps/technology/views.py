from django.db.models import Q, Prefetch
from django.shortcuts import get_object_or_404
from django.db.models.deletion import ProtectedError
from rest_framework import mixins, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from apps.accounts.permissions import IsTechnologyEditor
from .geometry import SUPPORTED_SHAPES, schematic_svg
from .models import JointTemplate, JointTemplateRule, JointGeometry, Part, Operation, SeamSpec
from .serializers import JointTemplateSerializer, JointGeometrySerializer, PartSerializer, PartDetailSerializer, OperationSerializer, SeamSpecSerializer


class ProtectedDeleteMixin:
    def perform_destroy(self, instance):
        try:
            super().perform_destroy(instance)
        except ProtectedError as exc:
            related = sorted({str(obj._meta.verbose_name) for obj in exc.protected_objects})
            raise ValidationError({'detail': 'Удаление невозможно: существуют связанные записи (' + ', '.join(related) + '). Сначала устраните связи.'}) from exc


class PartViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    permission_classes = [
    permissions.IsAuthenticated,
    IsTechnologyEditor,
]
    queryset = Part.objects.all()
    serializer_class = PartSerializer

    def get_serializer_class(self):
        # В списке возвращаем короткие записи; на странице детали нужны
        # вложенные операции и швы, иначе PartPage не сможет их показать.
        if self.action == "retrieve":
            return PartDetailSerializer
        return PartSerializer

    def get_queryset(self):
        """Ищем детали по номеру, названию и примечанию без смены прав доступа."""
        qs = super().get_queryset()
        search = self.request.query_params.get("search", "").strip()
        # Каждое слово должно встретиться хотя бы в одном из полей.
        for word in search.split():
            qs = qs.filter(
                Q(number__icontains=word)
                | Q(name__icontains=word)
                | Q(note__icontains=word)
            )
        return qs


class OperationViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    permission_classes = [
        permissions.IsAuthenticated,
        IsTechnologyEditor,
    ]
    queryset = Operation.objects.all()
    serializer_class = OperationSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action != 'list':
            return qs
        part = self.request.query_params.get('part')
        if part is not None:
            if not part.isascii() or not part.isdecimal() or len(part) > 18 or int(part) <= 0:
                raise ValidationError({'part': 'Ожидается ID детали'})
            qs = qs.filter(part_id=int(part))
        return qs


class SeamSpecViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    permission_classes = [
        permissions.IsAuthenticated,
        IsTechnologyEditor,
    ]
    queryset = SeamSpec.objects.all()
    serializer_class = SeamSpecSerializer

class JointTemplateViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    queryset = JointTemplate.objects.prefetch_related(Prefetch('rules', queryset=JointTemplateRule.objects.select_related('template').order_by('process', 'thickness_min'))).order_by('standard', 'designation', 'revision')
    serializer_class = JointTemplateSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        seam = self.request.query_params.get('seam')
        if seam:
            if not seam.isascii() or not seam.isdecimal() or len(seam) > 18 or int(seam) <= 0:
                raise ValidationError({'seam': 'Ожидается ID шва'})
            context['seam'] = get_object_or_404(SeamSpec.objects.select_related('material_1__group', 'material_2__group'), pk=int(seam))
        return context


class JointGeometryViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated, IsTechnologyEditor]
    queryset = JointGeometry.objects.select_related('seam', 'rule__template')
    serializer_class = JointGeometrySerializer

    def get_queryset(self):
        qs = super().get_queryset()
        seam = self.request.query_params.get('seam')
        if seam:
            if not seam.isascii() or not seam.isdecimal() or len(seam) > 18 or int(seam) <= 0:
                raise ValidationError({'seam': 'Ожидается ID шва'})
            qs = qs.filter(seam_id=int(seam))
        return qs

    @action(detail=False, methods=['get'])
    def schematics(self, request):
        return Response({shape: schematic_svg(shape) for shape in SUPPORTED_SHAPES})

    @action(detail=False, methods=['post'])
    def preview(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.preview())
