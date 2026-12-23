from django.contrib import admin

from .models import Customer, CustomerAddress, CustomerPriceList


class CustomerAddressInline(admin.TabularInline):
    model = CustomerAddress
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ["customer_code", "company_name", "customer_type", "state", "is_active"]
    list_filter = ["customer_type", "is_active", "state"]
    search_fields = ["customer_code", "company_name", "gstin"]
    readonly_fields = ["customer_code"]
    inlines = [CustomerAddressInline]


admin.site.register(CustomerPriceList)
