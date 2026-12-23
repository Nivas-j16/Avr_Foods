from rest_framework.routers import DefaultRouter

from .views import RawMaterialViewSet

router = DefaultRouter()
router.register("", RawMaterialViewSet, basename="raw-material")

urlpatterns = router.urls
