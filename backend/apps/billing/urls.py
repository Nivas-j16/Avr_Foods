from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import CompanySettingsView, InvoiceViewSet

router = DefaultRouter()
router.register("invoices", InvoiceViewSet, basename="invoice")

urlpatterns = router.urls + [
    path("company/", CompanySettingsView.as_view(), name="company-settings"),
]
