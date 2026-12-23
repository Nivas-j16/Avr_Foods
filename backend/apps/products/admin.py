from django.contrib import admin

from .models import Product, ProductCategory, ProductPriceHistory, ProductUnit


class ProductUnitInline(admin.TabularInline):
    model = ProductUnit
    extra = 0


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "is_active"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["sku", "name", "category", "standard_selling_price", "gst_percent", "is_active"]
    list_filter = ["category", "is_active"]
    search_fields = ["sku", "name"]
    inlines = [ProductUnitInline]


admin.site.register(ProductPriceHistory)
