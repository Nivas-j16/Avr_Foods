from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import MODULES, Role, RolePermission, User
from .roles import super_admin_role


class RolePermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = RolePermission
        fields = ["id", "module", "can_view", "can_create", "can_edit", "can_delete"]


class RoleSerializer(serializers.ModelSerializer):
    permissions = RolePermissionSerializer(many=True, read_only=True)

    class Meta:
        model = Role
        fields = ["id", "code", "name", "description", "is_system", "permissions"]
        read_only_fields = ["is_system"]


class UserSerializer(serializers.ModelSerializer):
    role = serializers.PrimaryKeyRelatedField(queryset=Role.objects.all(), allow_null=True, required=False)
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    password = serializers.CharField(write_only=True, required=False, allow_blank=False)
    # Set from the email when the account is created (see validate); not editable afterwards.
    username = serializers.CharField(required=False, max_length=150)

    class Meta:
        model = User
        fields = [
            "id", "username", "first_name", "last_name", "email", "phone", "role", "role_name",
            "is_active", "email_verified", "password", "last_login", "date_joined",
        ]
        read_only_fields = ["last_login", "date_joined", "email_verified"]

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        # Accounts sign in with their email, so the email is required and becomes the username.
        if self.instance is None:
            email = (attrs.get("email") or "").strip().lower()
            if not email:
                raise serializers.ValidationError({"email": "Enter the user's email. They sign in with it."})
            if User.objects.filter(email__iexact=email).exists():
                raise serializers.ValidationError({"email": "Another account already uses this email."})
            if not attrs.get("password"):
                raise serializers.ValidationError({"password": "Set a password for the new user."})
            attrs["email"] = email
            attrs["username"] = email
        else:
            attrs.pop("username", None)
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        user = User(**validated_data)
        if user.role_id is None:
            user.role = super_admin_role()  # single-role setup: every user is a Super Admin
        user.set_password(password)
        user.email_verified = True  # added by an administrator; there is no self sign-up
        user.is_active = True
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class ModuleList(serializers.Serializer):
    modules = serializers.ListField(child=serializers.ChoiceField(choices=MODULES))
