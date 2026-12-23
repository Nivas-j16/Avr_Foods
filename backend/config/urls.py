from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from common.health import HealthView

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/auth/", include("apps.authentication.urls")),
    path("api/users/", include("apps.users.urls")),
    path("api/products/", include("apps.products.urls")),
    path("api/customers/", include("apps.customers.urls")),
    path("api/suppliers/", include("apps.suppliers.urls")),
    path("api/raw-materials/", include("apps.raw_materials.urls")),
    path("api/orders/", include("apps.orders.urls")),
    path("api/purchases/", include("apps.purchases.urls")),
    path("api/inventory/", include("apps.inventory.urls")),
    path("api/production/", include("apps.production.urls")),
    path("api/dispatch/", include("apps.dispatch.urls")),
    path("api/billing/", include("apps.billing.urls")),
    path("api/payments/", include("apps.payments.urls")),
    path("api/reports/", include("apps.reports.urls")),
    path("api/employees/", include("apps.employees.urls")),
    path("api/dashboard/", include("apps.dashboard.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)  # serves media only when DEBUG is on
