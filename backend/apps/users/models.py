from django.contrib.auth.models import AbstractUser
from django.db import models

from common.models import TimeStampedModel

# Modules that role permissions can be configured for.
MODULES = [
    "dashboard", "products", "customers", "suppliers", "orders", "production",
    "raw_materials", "inventory", "purchases", "dispatch", "billing", "payments",
    "reports", "settings", "users", "employees",
]


class Role(TimeStampedModel):
    SUPER_ADMIN = "super_admin"

    code = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    is_system = models.BooleanField(default=False, help_text="System roles cannot be deleted.")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class RolePermission(TimeStampedModel):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permissions")
    module = models.CharField(max_length=50, choices=[(m, m) for m in MODULES])
    can_view = models.BooleanField(default=False)
    can_create = models.BooleanField(default=False)
    can_edit = models.BooleanField(default=False)
    can_delete = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "module"], name="unique_role_module_permission"),
        ]

    def __str__(self):
        return f"{self.role.code}:{self.module}"


class User(AbstractUser):
    role = models.ForeignKey(Role, on_delete=models.PROTECT, null=True, blank=True, related_name="users")
    phone = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    # Self-registered accounts start unverified and inactive until an administrator approves them.
    email_verified = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)

    @property
    def is_super_admin(self) -> bool:
        return bool(self.role and self.role.code == Role.SUPER_ADMIN)

    def has_module_action(self, module: str, action: str) -> bool:
        """action is one of: view, create, edit, delete."""
        if not self.is_active or self.role is None:
            return False
        perm = self.role.permissions.filter(module=module).first()
        if perm is None:
            return False
        return bool(getattr(perm, f"can_{action}", False))


class LoginHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="logins")
    username = models.CharField(max_length=150)
    success = models.BooleanField(default=False)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["username", "created_at"])]
