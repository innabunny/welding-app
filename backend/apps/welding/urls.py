
from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    InspectionViewSet,
    OperationRunViewSet,
    PartInstanceViewSet,
    WeldingSessionViewSet,
    WeldViewSet,
    RouteCodeViewSet,
    ArcRunViewSet,
    NodeStateViewSet,
    UtilizationViewSet,
    WeldDecisionViewSet,
    DeviationViewSet,
    TelemetrySummaryView,
    CardTapViewSet,
    SourcePowerHistoryView,
)

router = DefaultRouter()
router.register("instances", PartInstanceViewSet, basename="part-instance")
router.register("welds", WeldViewSet, basename="weld")
router.register("operation-runs", OperationRunViewSet, basename="operation-run")
router.register("inspections", InspectionViewSet, basename="inspection")
router.register("welding-sessions", WeldingSessionViewSet, basename="welding-session")
router.register("route-codes", RouteCodeViewSet, basename="route-code")
router.register("arcs", ArcRunViewSet, basename="arc")
router.register("nodes", NodeStateViewSet, basename="node")
router.register("utilization", UtilizationViewSet, basename="utilization")
router.register("weld-decisions", WeldDecisionViewSet, basename="weld-decision")
router.register("deviations", DeviationViewSet, basename="deviation")
router.register("card-taps", CardTapViewSet, basename="card-tap")

urlpatterns = [
    path("telemetry-summary/", TelemetrySummaryView.as_view()),
    path("equipment/<int:equipment_id>/source-periods/", SourcePowerHistoryView.as_view()),
    path("equipment/<int:equipment_id>/source-periods/<int:period_id>/", SourcePowerHistoryView.as_view()),
    *router.urls,
]