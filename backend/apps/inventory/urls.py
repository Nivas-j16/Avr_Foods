from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AdjustView,
    FinishedStockViewSet,
    MovementViewSet,
    RawStockViewSet,
    SummaryView,
    TransferView,
    WarehouseViewSet,
)

router = DefaultRouter()
router.register("warehouses", WarehouseViewSet, basename="warehouse")
router.register("raw-materials", RawStockViewSet, basename="raw-stock")
router.register("finished-goods", FinishedStockViewSet, basename="fg-stock")
router.register("movements", MovementViewSet, basename="stock-movement")

urlpatterns = router.urls + [
    path("adjust/", AdjustView.as_view(), name="stock-adjust"),
    path("transfer/", TransferView.as_view(), name="stock-transfer"),
    path("summary/", SummaryView.as_view(), name="stock-summary"),
]
