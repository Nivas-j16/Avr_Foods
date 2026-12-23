"""
Roles. AVR Foods uses one role, Super Admin, for every user: sign-ups and new users get it
automatically. The per-module permission engine (RolePermission) is kept, so narrower roles
can come back later; the tests use TEST_ROLE_PRESETS to prove it still restricts access.
"""
from apps.users.models import MODULES, Role, RolePermission

ALL = {"view": True, "create": True, "edit": True, "delete": True}
VIEW = {"view": True, "create": False, "edit": False, "delete": False}
VIEW_EDIT = {"view": True, "create": True, "edit": True, "delete": False}

# AVR Foods uses a single role: every user is a Super Admin with full access.
SUPER_ADMIN_CODE = "super_admin"
ROLE_DEFAULTS = {
    (SUPER_ADMIN_CODE, "Super Admin", "Complete system access"): {m: ALL for m in MODULES},
}

# Narrower roles are not created in the application. The per-module permission engine is
# kept, and the automated tests use these presets to prove it still restricts access.
TEST_ROLE_PRESETS = {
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


def apply_roles(presets):
    for (code, name, desc), perms in presets.items():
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


def super_admin_role():
    """The Super Admin role, created with full permissions if the seed has not run yet."""
    role = Role.objects.filter(code=SUPER_ADMIN_CODE).first()
    if role is None:
        apply_roles(ROLE_DEFAULTS)
        role = Role.objects.get(code=SUPER_ADMIN_CODE)
    return role
