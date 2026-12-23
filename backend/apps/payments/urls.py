from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import CustomerLedgerView, PaymentViewSet, SupplierBalanceView, SupplierPaymentViewSet

router = DefaultRouter()
router.register("customer-payments", PaymentViewSet, basename="payment")
router.register("supplier-payments", SupplierPaymentViewSet, basename="supplier-payment")

urlpatterns = router.urls + [
    path("customer-ledger/", CustomerLedgerView.as_view(), name="customer-ledger"),
    path("supplier-balance/", SupplierBalanceView.as_view(), name="supplier-balance"),
]
