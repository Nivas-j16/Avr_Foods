"""
Switch to a single role. Every existing user becomes a Super Admin, verified sign-ups that were
waiting for approval are activated, and all other roles are removed. Users who were deliberately
deactivated (they already had a role) stay deactivated.
"""
from django.db import migrations

# Frozen copy of apps.users.models.MODULES at the time of this migration.
MODULES = [
    "dashboard", "products", "customers", "suppliers", "orders", "production",
    "raw_materials", "inventory", "purchases", "dispatch", "billing", "payments",
    "reports", "settings", "users", "employees",
]


def to_single_role(apps, schema_editor):
    Role = apps.get_model("users", "Role")
    RolePermission = apps.get_model("users", "RolePermission")
    User = apps.get_model("users", "User")
    if not Role.objects.exists() and not User.objects.exists():
        return  # fresh database: seed_initial_data creates the role

    super_admin, _ = Role.objects.update_or_create(
        code="super_admin",
        defaults={"name": "Super Admin", "description": "Complete system access", "is_system": True},
    )
    for module in MODULES:
        RolePermission.objects.update_or_create(
            role=super_admin, module=module,
            defaults={"can_view": True, "can_create": True, "can_edit": True, "can_delete": True},
        )
    # Verified sign-ups awaiting approval (no role yet) get in now.
    User.objects.filter(role__isnull=True, email_verified=True, is_active=False).update(is_active=True)
    User.objects.exclude(role=super_admin).update(role=super_admin)
    Role.objects.exclude(pk=super_admin.pk).delete()


class Migration(migrations.Migration):
    dependencies = [("users", "0003_alter_rolepermission_module")]

    operations = [migrations.RunPython(to_single_role, migrations.RunPython.noop)]
