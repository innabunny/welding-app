from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import OperationViewSet, PartViewSet, SeamSpecViewSet, JointTemplateViewSet, JointGeometryViewSet

router = DefaultRouter()
router.register("parts", PartViewSet, basename="part")
router.register("seams", SeamSpecViewSet, basename="seam")
router.register("operations", OperationViewSet, basename="operation")

router.register("joint-templates", JointTemplateViewSet, basename="joint-template")
router.register("joint-geometries", JointGeometryViewSet, basename="joint-geometry")

urlpatterns = router.urls