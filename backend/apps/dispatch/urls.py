from rest_framework.routers import DefaultRouter

from .views import DispatchViewSet

router = DefaultRouter()
router.register("", DispatchViewSet, basename="dispatch")

urlpatterns = router.urls
