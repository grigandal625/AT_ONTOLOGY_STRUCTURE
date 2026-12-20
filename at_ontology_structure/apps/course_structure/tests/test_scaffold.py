from django.test import SimpleTestCase

from at_ontology_structure.base_server.db_router import DBRouter


class ScaffoldTest(SimpleTestCase):
    def test_router_routes_ontology_apps(self):
        ontology_model = type("M", (), {"_meta": type("Meta", (), {"app_label": "ontology"})})()
        auth_model = type("M", (), {"_meta": type("Meta", (), {"app_label": "auth"})})()
        router = DBRouter()
        assert router.db_for_read(ontology_model) == "ontology"
        assert router.db_for_read(auth_model) is None
        assert router.allow_migrate("ontology", "ontology_model") is True
        assert router.allow_migrate("default", "ontology_model") is False
        assert router.allow_migrate("ontology", "auth") is False
        assert router.allow_migrate("default", "auth") is True
