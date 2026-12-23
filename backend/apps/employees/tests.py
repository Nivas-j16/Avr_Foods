from datetime import date, timedelta

from django.utils import timezone

from apps.employees.models import Attendance, Employee
from common.testing import BaseAPITest, make_user


def previous_month():
    """A month that is fully in the past, whatever today is."""
    d = timezone.localdate().replace(day=1) - timedelta(days=20)
    return d.year, d.month


class EmployeeTests(BaseAPITest):
    def setUp(self):
        self.admin = make_user("hr_admin", "admin")
        self.login_as(self.admin)
        self.ravi = Employee.objects.create(name="Ravi Kumar", department="PRODUCTION", date_of_joining=date(2020, 1, 1))
        self.meena = Employee.objects.create(name="Meena S", department="PACKING", date_of_joining=date(2020, 1, 1))
        self.year, self.month = previous_month()

    def day(self, n):
        return date(self.year, self.month, n)

    def mark(self, day, entries):
        return self.client.post("/api/employees/attendance/mark/", {
            "date": day.isoformat(), "entries": entries,
        }, format="json")

    def test_create_employee_gets_code_and_validates_phone(self):
        resp = self.client.post("/api/employees/people/", {"name": "Arun", "phone": "9876543210", "department": "DISPATCH"}, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertTrue(resp.data["employee_code"].startswith("EMP-"))
        bad = self.client.post("/api/employees/people/", {"name": "Bad", "phone": "123"}, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_mark_and_remark_keeps_one_record_per_day(self):
        self.assertEqual(self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "P"}]).status_code, 200)
        self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "H"}])
        records = Attendance.objects.filter(employee=self.ravi, date=self.day(1))
        self.assertEqual(records.count(), 1)
        self.assertEqual(records.first().status, "H")

    def test_null_status_clears_mark(self):
        self.mark(self.day(2), [{"employee": self.ravi.pk, "status": "P"}])
        self.mark(self.day(2), [{"employee": self.ravi.pk, "status": None}])
        self.assertFalse(Attendance.objects.filter(employee=self.ravi, date=self.day(2)).exists())

    def test_future_date_and_before_joining_rejected(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        self.assertEqual(self.mark(tomorrow, [{"employee": self.ravi.pk, "status": "P"}]).status_code, 400)
        late_joiner = Employee.objects.create(name="New", date_of_joining=timezone.localdate())
        resp = self.mark(timezone.localdate() - timedelta(days=1), [{"employee": late_joiner.pk, "status": "P"}])
        self.assertEqual(resp.status_code, 400)

    def test_month_sheet_summary_and_worked_days(self):
        self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "P"}, {"employee": self.meena.pk, "status": "A"}])
        self.mark(self.day(2), [{"employee": self.ravi.pk, "status": "P"}, {"employee": self.meena.pk, "status": "L"}])
        self.mark(self.day(3), [{"employee": self.ravi.pk, "status": "H"}])
        sheet = self.client.get("/api/employees/attendance/month/", {"year": self.year, "month": self.month}).data
        ravi = next(e for e in sheet["employees"] if e["id"] == self.ravi.pk)
        self.assertEqual(ravi["days"]["1"], "P")
        self.assertEqual(ravi["days"]["3"], "H")
        self.assertIsNone(ravi["days"]["4"])
        self.assertEqual(ravi["summary"]["present"], 2)
        self.assertEqual(ravi["summary"]["half_day"], 1)
        self.assertEqual(ravi["summary"]["worked_days"], "2.5")
        meena = next(e for e in sheet["employees"] if e["id"] == self.meena.pk)
        self.assertEqual((meena["summary"]["absent"], meena["summary"]["leave"]), (1, 1))

    def test_delete_without_history_deletes_with_history_archives(self):
        temp = Employee.objects.create(name="Temp worker")
        resp = self.client.delete(f"/api/employees/people/{temp.pk}/")
        self.assertTrue(resp.data["deleted"])
        self.assertFalse(Employee.objects.filter(pk=temp.pk).exists())

        self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "P"}])
        resp = self.client.delete(f"/api/employees/people/{self.ravi.pk}/")
        self.assertTrue(resp.data["archived"])
        self.ravi.refresh_from_db()
        self.assertFalse(self.ravi.is_active)
        self.assertTrue(Attendance.objects.filter(employee=self.ravi).exists())

    def test_archived_employee_still_shown_in_months_with_attendance(self):
        self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "P"}])
        self.client.delete(f"/api/employees/people/{self.ravi.pk}/")
        old = self.client.get("/api/employees/attendance/month/", {"year": self.year, "month": self.month}).data
        self.assertIn(self.ravi.pk, [e["id"] for e in old["employees"]])
        now = timezone.localdate()
        current = self.client.get("/api/employees/attendance/month/", {"year": now.year, "month": now.month}).data
        self.assertNotIn(self.ravi.pk, [e["id"] for e in current["employees"]])

    def test_locked_month_cannot_be_changed_until_unlocked(self):
        self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "P"}])
        self.assertEqual(self.client.post("/api/employees/attendance/lock/", {"year": self.year, "month": self.month}, format="json").status_code, 200)
        blocked = self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "A"}])
        self.assertEqual(blocked.status_code, 400)
        self.assertIn("locked", str(blocked.data))
        self.assertTrue(self.client.get("/api/employees/attendance/month/", {"year": self.year, "month": self.month}).data["locked"])
        unlock = self.client.delete("/api/employees/attendance/lock/", {"year": self.year, "month": self.month}, format="json")
        self.assertEqual(unlock.status_code, 200)
        self.assertEqual(self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "A"}]).status_code, 200)

    def test_production_manager_marks_and_locks_but_cannot_unlock_or_delete(self):
        self.login_as(make_user("floor_mgr", "production_manager"))
        self.assertEqual(self.mark(self.day(5), [{"employee": self.ravi.pk, "status": "P"}]).status_code, 200)
        self.assertEqual(self.client.post("/api/employees/attendance/lock/", {"year": self.year, "month": self.month}, format="json").status_code, 200)
        self.assertEqual(self.client.delete("/api/employees/attendance/lock/", {"year": self.year, "month": self.month}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/employees/people/{self.meena.pk}/").status_code, 403)

    def test_staff_without_employee_access_is_blocked(self):
        self.login_as(make_user("plain_staff", "staff"))
        self.assertEqual(self.client.get("/api/employees/people/").status_code, 403)
        self.assertEqual(self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "P"}]).status_code, 403)

    def test_monthly_export_excel_and_pdf(self):
        self.mark(self.day(1), [{"employee": self.ravi.pk, "status": "P"}, {"employee": self.meena.pk, "status": "A"}])
        params = {"year": self.year, "month": self.month}
        xlsx = self.client.get("/api/employees/attendance/export/", {**params, "export": "xlsx"})
        self.assertEqual(xlsx.status_code, 200)
        self.assertTrue(xlsx.content.startswith(b"PK"))
        self.assertIn(f"attendance_{self.year}-{self.month:02d}.xlsx", xlsx["Content-Disposition"])
        pdf = self.client.get("/api/employees/attendance/export/", {**params, "export": "pdf"})
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_bad_month_rejected(self):
        self.assertEqual(self.client.get("/api/employees/attendance/month/", {"year": 2026, "month": 13}).status_code, 400)
