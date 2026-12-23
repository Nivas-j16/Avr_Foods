from django.db import transaction
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from .models import Customer, CustomerPriceList
from .serializers import (
    CustomerPriceListSerializer,
    CustomerPriceSerializer,
    CustomerSerializer,
)


class CustomerFilter(filters.FilterSet):
    customer_type = filters.CharFilter()
    is_active = filters.BooleanFilter()

    class Meta:
        model = Customer
        fields = ["customer_type", "is_active", "state"]


class CustomerViewSet(viewsets.ModelViewSet):
    """Enterprise customers. Requires the `customers` module."""

    module = "customers"
    serializer_class = CustomerSerializer
    permission_classes = [ModulePermission]
    queryset = Customer.objects.prefetch_related("addresses").order_by("company_name")
    filterset_class = CustomerFilter
    search_fields = ["customer_code", "company_name", "contact_person", "mobile", "gstin"]
    ordering_fields = ["company_name", "customer_code", "created_at"]
    edit_actions = ("activate", "deactivate")

    def perform_create(self, serializer):
        customer = serializer.save()
        log_action(self.request.user, "create", customer)

    def perform_update(self, serializer):
        customer = serializer.save()
        log_action(self.request.user, "update", customer)

    def perform_destroy(self, instance):
        # Customers are deactivated, not deleted, to keep invoice history valid.
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        log_action(self.request.user, "deactivate", instance)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return self._set_active(request, True)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        return self._set_active(request, False)

    def _set_active(self, request, active):
        customer = self.get_object()
        customer.is_active = active
        customer.save(update_fields=["is_active"])
        log_action(request.user, "activate" if active else "deactivate", customer)
        return Response(self.get_serializer(customer).data)

    @action(detail=True, methods=["get", "put"], url_path="price-list")
    def price_list(self, request, pk=None):
        customer = self.get_object()
        if request.method == "GET":
            qs = CustomerPriceList.objects.filter(customer=customer).select_related("product")
            return Response(CustomerPriceSerializer(qs, many=True).data)

        # PUT replaces the whole list atomically.
        serializer = CustomerPriceListSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        products = [item["product"].pk for item in serializer.validated_data]
        if len(products) != len(set(products)):
            return Response({"detail": "Each product can appear only once."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            CustomerPriceList.objects.filter(customer=customer).delete()
            CustomerPriceList.objects.bulk_create([
                CustomerPriceList(customer=customer, product=item["product"], price=item["price"])
                for item in serializer.validated_data
            ])
        log_action(request.user, "update_price_list", customer)
        qs = CustomerPriceList.objects.filter(customer=customer).select_related("product")
        return Response(CustomerPriceSerializer(qs, many=True).data)
