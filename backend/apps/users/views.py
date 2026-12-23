from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from .models import MODULES, Role, User
from .roles import super_admin_role
from .serializers import RoleSerializer, UserSerializer


class UserViewSet(viewsets.ModelViewSet):
    """Manage staff accounts. Requires the `users` module."""

    module = "users"
    serializer_class = UserSerializer
    permission_classes = [ModulePermission]
    queryset = User.objects.select_related("role").order_by("username")
    search_fields = ["username", "first_name", "last_name", "email"]
    filterset_fields = ["role", "is_active"]
    edit_actions = ("deactivate", "activate")

    def perform_create(self, serializer):
        user = serializer.save()
        log_action(self.request.user, "create", user)

    def perform_update(self, serializer):
        user = serializer.save()
        log_action(self.request.user, "update", user)

    def perform_destroy(self, instance):
        # Accounts are deactivated, never deleted, to keep audit history intact.
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        log_action(self.request.user, "deactivate", instance)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        user = self.get_object()
        if not user.email_verified:
            return Response({"detail": "This user has not verified their email yet."}, status=400)
        if user.role is None:
            user.role = super_admin_role()  # single-role setup
        user.is_active = True
        user.save(update_fields=["is_active", "role"])
        log_action(request.user, "activate", user)
        return Response(self.get_serializer(user).data)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        user = self.get_object()
        if user == request.user:
            return Response({"detail": "You cannot deactivate your own account."}, status=400)
        user.is_active = False
        user.save(update_fields=["is_active"])
        log_action(request.user, "deactivate", user)
        return Response(self.get_serializer(user).data)


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """Roles and their module permissions (read-only; configured via seed/admin)."""

    module = "users"
    serializer_class = RoleSerializer
    permission_classes = [ModulePermission]
    queryset = Role.objects.prefetch_related("permissions").order_by("name")
    pagination_class = None

    @action(detail=False, methods=["get"])
    def modules(self, request):
        return Response({"modules": MODULES})
