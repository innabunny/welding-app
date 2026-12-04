from django.db.models import Q
from rest_framework import viewsets, permissions
from apps.accounts.permissions import IsTechnologyEditor
from .models import Part, Operation, SeamSpec
from .serializers import PartSerializer, PartDetailSerializer, OperationSerializer, SeamSpecSerializer


class PartViewSet(viewsets.ModelViewSet):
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


class OperationViewSet(viewsets.ModelViewSet):
    permission_classes = [
        permissions.IsAuthenticated,
        IsTechnologyEditor,
    ]
    queryset = Operation.objects.all()
    serializer_class = OperationSerializer


class SeamSpecViewSet(viewsets.ModelViewSet):
    permission_classes = [
        permissions.IsAuthenticated,
        IsTechnologyEditor,
    ]
    queryset = SeamSpec.objects.all()
    serializer_class = SeamSpecSerializer