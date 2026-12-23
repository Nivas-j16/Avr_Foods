from django.core.management.base import BaseCommand
from django.db import transaction

from apps.inventory.services import default_warehouse
from apps.products.models import ProductCategory
from apps.users.models import MODULES, Role, RolePermission

ALL = {"view": True, "create": True, "edit": True, "delete": True}
VIEW = {"view": True, "create": False, "edit": False, "delete": False}
VIEW_EDIT = {"view": True, "create": True, "edit": True, "delete": False}

# Default module permissions per role (editable later in the Role admin).
ROLE_DEFAULTS = {
    ("super_admin", "Super Admin", "Complete system access"): {m: ALL for m in MODULES},
    ("admin", "Admin", "Business operations and settings"): dict(
        {m: ALL for m in MODULES if m != "users"}, users=VIEW_EDIT
    ),
    ("production_manager", "Production Manager", "Production and batches"): {
        "dashboard": VIEW, "products": VIEW, "raw_materials": VIEW_EDIT,
        "inventory": VIEW, "production": ALL, "employees": VIEW_EDIT,
    },
    ("inventory_manager", "Inventory Manager", "Raw materials and stock"): {
        "dashboard": VIEW, "products": VIEW, "raw_materials": ALL,
        "inventory": ALL, "reports": VIEW,
    },
    ("purchase_manager", "Purchase Manager", "Purchases and suppliers"): {
        "dashboard": VIEW, "suppliers": ALL, "purchases": ALL, "raw_materials": VIEW,
    },
    ("sales_manager", "Sales Manager", "Customers and orders"): {
        "dashboard": VIEW, "products": VIEW, "customers": ALL, "orders": ALL,
    },
    ("accounts_manager", "Accounts Manager", "Billing and payments"): {
        "dashboard": VIEW, "customers": VIEW, "orders": VIEW, "billing": ALL,
        "payments": ALL, "reports": VIEW,
    },
    ("dispatch_manager", "Dispatch Manager", "Dispatch and delivery"): {
        "dashboard": VIEW, "orders": VIEW, "inventory": VIEW, "dispatch": ALL,
    },
    ("staff", "Staff", "Assigned module access"): {"dashboard": VIEW},
}

CATEGORIES = [
    ("IDLI", "Idli Batter"),
    ("DOSA", "Dosa Batter"),
    ("MIXED", "Mixed Batter"),
    ("SPECIAL", "Special Batter"),
    ("OTHER", "Other Food Products"),
]


class Command(BaseCommand):
    help = "Create default roles, role permissions and product categories. Safe to re-run."

    @transaction.atomic
    def handle(self, *args, **options):
        for (code, name, desc), perms in ROLE_DEFAULTS.items():
            role, _ = Role.objects.update_or_create(
                code=code, defaults={"name": name, "description": desc, "is_system": True}
            )
            for module, actions in perms.items():
                RolePermission.objects.update_or_create(
                    role=role,
                    module=module,
                    defaults={
                        "can_view": actions["view"],
                        "can_create": actions["create"],
                        "can_edit": actions["edit"],
                        "can_delete": actions["delete"],
                    },
                )
        for code, name in CATEGORIES:
            ProductCategory.objects.get_or_create(code=code, defaults={"name": name})
        default_warehouse()
        self.stdout.write(self.style.SUCCESS("Seeded roles, role permissions and product categories."))
