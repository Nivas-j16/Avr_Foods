from rest_framework import serializers

from .models import Attendance, Employee


class EmployeeSerializer(serializers.ModelSerializer):
    department_label = serializers.CharField(source="get_department_display", read_only=True)

    class Meta:
        model = Employee
        fields = [
            "id", "employee_code", "name", "phone", "email", "designation", "department", "department_label",
            "date_of_joining", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["employee_code", "created_at", "updated_at"]


class MarkEntrySerializer(serializers.Serializer):
    employee = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.all())
    status = serializers.ChoiceField(choices=Attendance.Status.choices, allow_null=True, required=False)
    check_in = serializers.TimeField(required=False, allow_null=True)
    check_out = serializers.TimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)


class MarkSerializer(serializers.Serializer):
    date = serializers.DateField()
    entries = MarkEntrySerializer(many=True)

    def validate_entries(self, value):
        if not value:
            raise serializers.ValidationError("Mark at least one employee.")
        ids = [e["employee"].pk for e in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Each employee can appear only once per day.")
        return value


class MonthSerializer(serializers.Serializer):
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    month = serializers.IntegerField(min_value=1, max_value=12)
