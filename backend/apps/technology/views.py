from rest_framework import viewsets, permissions
from apps.accounts.permissions import IsTechnologyEditor
from .models import Part, Operation, SeamSpec
from .serializers import PartSerializer, OperationSerializer, SeamSpecSerializer


class PartViewSet(viewsets.ModelViewSet):
    permission_classes = [
    permissions.IsAuthenticated,
    IsTechnologyEditor,
]
    queryset = Part.objects.all()
    serializer_class = PartSerializer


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