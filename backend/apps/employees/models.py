from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.customers.models import mobile_validator
from common.models import TimeStampedModel


class Employee(TimeStampedModel):
    """A worker whose attendance is tracked. Not the same as a login user: most staff never sign in."""

    class Department(models.TextChoices):
        PRODUCTION = "PRODUCTION", "Production"
        PACKING = "PACKING", "Packing"
        DISPATCH = "DISPATCH", "Dispatch / delivery"
        SALES = "SALES", "Sales"
        ACCOUNTS = "ACCOUNTS", "Accounts"
        OFFICE = "OFFICE", "Office / admin"
        OTHER = "OTHER", "Other"

    employee_code = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=10, blank=True, validators=[mobile_validator])
    email = models.EmailField(blank=True)
    designation = models.CharField(max_length=100, blank=True)
    department = models.CharField(max_length=20, choices=Department.choices, default=Department.PRODUCTION)
    date_of_joining = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True, help_text="Archived employees keep their attendance history.")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.employee_code} {self.name}"

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new and not self.employee_code:
            self.employee_code = f"EMP-{self.pk:04d}"
            Employee.objects.filter(pk=self.pk).update(employee_code=self.employee_code)


class Attendance(models.Model):
    """One mark per employee per day."""

    class Status(models.TextChoices):
        PRESENT = "P", "Present"
        ABSENT = "A", "Absent"
        HALF_DAY = "H", "Half day"
        LEAVE = "L", "Leave"
        HOLIDAY = "HO", "Holiday"
        WEEK_OFF = "WO", "Week off"

    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="attendance")
    date = models.DateField()
    status = models.CharField(max_length=2, choices=Status.choices)
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    notes = models.CharField(max_length=200, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["employee", "date"], name="one_attendance_per_employee_per_day")]
        indexes = [models.Index(fields=["date"])]
        ordering = ["date"]


class AttendanceMonthLock(models.Model):
    """A locked month cannot be edited, so its stored attendance stays final."""

    year = models.PositiveIntegerField()
    month = models.PositiveSmallIntegerField()
    locked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    locked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["year", "month"], name="one_lock_per_month")]
