from django.core.management.base import BaseCommand
from django.db import transaction

from apps.inventory.services import default_warehouse
from apps.products.models import ProductCategory
from apps.users.roles import ROLE_DEFAULTS, apply_roles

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
        apply_roles(ROLE_DEFAULTS)
        for code, name in CATEGORIES:
            ProductCategory.objects.get_or_create(code=code, defaults={"name": name})
        default_warehouse()
        self.stdout.write(self.style.SUCCESS("Seeded roles, role permissions and product categories."))
