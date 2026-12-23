from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AttendanceExportView, AttendanceLockView, AttendanceMarkView, AttendanceMonthView, EmployeeViewSet

router = DefaultRouter()
router.register("people", EmployeeViewSet, basename="employee")

urlpatterns = router.urls + [
    path("attendance/month/", AttendanceMonthView.as_view(), name="attendance-month"),
    path("attendance/mark/", AttendanceMarkView.as_view(), name="attendance-mark"),
    path("attendance/lock/", AttendanceLockView.as_view(), name="attendance-lock"),
    path("attendance/export/", AttendanceExportView.as_view(), name="attendance-export"),
]
