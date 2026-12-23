from rest_framework.permissions import BasePermission

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")

# Maps HTTP methods to the action set in Role permissions.
METHOD_ACTIONS = {
    "GET": "view",
    "HEAD": "view",
    "OPTIONS": "view",
    "POST": "create",
    "PUT": "edit",
    "PATCH": "edit",
    "DELETE": "delete",
}


class ModulePermission(BasePermission):
    """
    Role-based module permission check.

    A view declares `module` (e.g. "products"). Each request is mapped to an
    action (view/create/edit/delete) and checked against the user's role.
    Views may list `edit_actions` (custom POST actions that modify data,
    e.g. "activate") so they are checked as "edit" instead of "create".
    super_admin and Django superusers bypass module checks.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.is_super_admin:
            return True

        module = getattr(view, "module", None)
        if not module:
            return False

        action = METHOD_ACTIONS.get(request.method, "view")
        if request.method == "POST" and getattr(view, "action", None) in getattr(view, "edit_actions", ()):
            action = "edit"
        return user.has_module_action(module, action)
