from django.urls import path

from .views import ReportCatalogView, ReportView

urlpatterns = [
    path("catalog/", ReportCatalogView.as_view(), name="report-catalog"),
    path("<str:key>/", ReportView.as_view(), name="report"),
]
