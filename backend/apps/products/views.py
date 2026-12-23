from django_filters import rest_framework as filters
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit_logs.services import log_action
from common.permissions import ModulePermission

from .models import Product, ProductCategory
from .serializers import (
    ProductCategorySerializer,
    ProductPriceHistorySerializer,
    ProductSerializer,
)


class ProductFilter(filters.FilterSet):
    category = filters.NumberFilter(field_name="category_id")
    is_active = filters.BooleanFilter()

    class Meta:
        model = Product
        fields = ["category", "is_active", "unit"]


class ProductViewSet(viewsets.ModelViewSet):
    """Product master. Requires the `products` module."""

    module = "products"
    serializer_class = ProductSerializer
    permission_classes = [ModulePermission]
    queryset = Product.objects.select_related("category").prefetch_related("units").order_by("name")
    filterset_class = ProductFilter
    search_fields = ["sku", "name", "description"]
    ordering_fields = ["name", "sku", "standard_selling_price", "created_at"]
    edit_actions = ("activate", "deactivate")

    def perform_create(self, serializer):
        product = serializer.save()
        log_action(self.request.user, "create", product)

    def perform_update(self, serializer):
        product = serializer.save()
        log_action(self.request.user, "update", product)

    def perform_destroy(self, instance):
        # Products are deactivated, not deleted, because they appear on past invoices.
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
        product = self.get_object()
        product.is_active = active
        product.save(update_fields=["is_active"])
        log_action(request.user, "activate" if active else "deactivate", product)
        return Response(self.get_serializer(product).data)

    @action(detail=True, methods=["get"])
    def price_history(self, request, pk=None):
        product = self.get_object()
        qs = product.price_history.select_related("changed_by")
        page = self.paginate_queryset(qs)
        serializer = ProductPriceHistorySerializer(page, many=True)
        return self.get_paginated_response(serializer.data)


class ProductCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    module = "products"
    serializer_class = ProductCategorySerializer
    permission_classes = [ModulePermission]
    queryset = ProductCategory.objects.filter(is_active=True).order_by("name")
    pagination_class = None
