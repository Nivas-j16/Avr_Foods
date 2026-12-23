from rest_framework.routers import DefaultRouter
from django.urls import path

from .views import BatchViewSet, PlanViewSet, ProductionSummaryView, RecipeViewSet

router = DefaultRouter()
router.register("recipes", RecipeViewSet, basename="recipe")
router.register("plans", PlanViewSet, basename="production-plan")
router.register("batches", BatchViewSet, basename="production-batch")

urlpatterns = router.urls + [
    path("summary/", ProductionSummaryView.as_view(), name="production-summary"),
]
