from adrf.routers import DefaultRouter
from django.urls import include
from django.urls import path

from at_ontology_structure.apps.course_structure.views import ElementViewSet
from at_ontology_structure.apps.course_structure.views import OntologyModelSettingsViewSet
from at_ontology_structure.apps.course_structure.views import OntologyModelViewSet
from at_ontology_structure.apps.course_structure.views import OntologyViewSet
from at_ontology_structure.utils.routers import NestedDefaultRouter

router = DefaultRouter()
router.register(r"ontology-models", OntologyModelViewSet, basename="ontology-models")
router.register(r"ontologies", OntologyViewSet, basename="ontologies")
router.register(r"ontology-model-settings", OntologyModelSettingsViewSet, basename="ontology-model-settings")

elements_router = NestedDefaultRouter(router, r"ontologies", lookup="ontology")
elements_router.register(r"elements", ElementViewSet, basename="ontology-elements")

urlpatterns = [
    path("", include(router.urls)),
    path("", include(elements_router.urls)),
]
