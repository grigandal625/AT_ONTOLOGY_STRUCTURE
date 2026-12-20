from asgiref.sync import async_to_sync
from django.test import TestCase
from rest_framework.test import APIClient

from at_ontology_structure.apps.course_structure import service
from at_ontology_structure.apps.course_structure.tests.helpers import auth_as
from at_ontology_structure.apps.course_structure.tests.helpers import load_test_models


class APITestCase(TestCase):
    databases = {"default", "ontology"}

    @classmethod
    def setUpTestData(cls):
        cls.model, cls.old_model = load_test_models()

    def setUp(self):
        self.client = APIClient()

    def _create_public(self, name="Public"):
        return async_to_sync(service.create_ontology)(
            {"name": name, "ontology_model_id": str(self.model.id), "is_public": True}, user_id=None
        )

    def _create_personal(self, name="Personal", user_id=42):
        return async_to_sync(service.create_ontology)(
            {"name": name, "ontology_model_id": str(self.model.id), "is_public": False}, user_id=user_id
        )

    def test_models_endpoint_filters_compatible(self):
        response = self.client.get("/api/ontology-models/?compatible=true")
        assert response.status_code == 200
        assert [model["name"] for model in response.json()] == [
            "applied-course-discipline-types-v20_12_2026"
        ]

    def test_models_endpoint_lists_all_with_compatibility_flag(self):
        response = self.client.get("/api/ontology-models/")
        assert response.status_code == 200
        by_name = {model["name"]: model for model in response.json()}
        assert by_name["applied-course-discipline-types-v20_12_2026"]["compatible"] is True
        assert by_name["applied-course-discipline-types"]["compatible"] is False
        assert by_name["applied-course-discipline-types"]["errors"]

    def test_models_endpoint_is_read_only_list(self):
        assert self.client.post("/api/ontology-models/", {}, format="json").status_code in (404, 405)
        assert self.client.get(f"/api/ontology-models/{self.model.id}/").status_code in (404, 405)

    def test_list_splits_public_personal_and_requires_token_for_personal(self):
        public = self._create_public()
        personal = self._create_personal()
        response = self.client.get(f"/api/ontologies/?models={self.model.name}")
        assert response.status_code == 200
        body = response.json()
        assert [ontology["id"] for ontology in body["public"]] == [public["id"]]
        assert body["personal"] == []
        with auth_as(42):
            response = self.client.get(
                f"/api/ontologies/?models={self.model.name}", HTTP_AUTHORIZATION="Token tok"
            )
        assert [ontology["id"] for ontology in response.json()["personal"]] == [personal["id"]]

    def test_list_accepts_any_existing_model_names_including_incompatible(self):
        self._create_public()
        response = self.client.get(
            f"/api/ontologies/?models={self.model.name},normative-types"
        )
        assert response.status_code == 200
        assert response.json()["public"]
        response = self.client.get("/api/ontologies/?models=normative-types")
        assert response.status_code == 200
        response = self.client.get("/api/ontologies/?models=unknown-model")
        assert response.status_code == 400

    def test_create_public_and_personal_permissions(self):
        payload = {"name": "NewPub", "ontology_model_id": str(self.model.id), "is_public": True}
        response = self.client.post("/api/ontologies/", payload, format="json")
        assert response.status_code == 201 and response.json()["user_id"] is None

        payload = {"name": "NewPers", "ontology_model_id": str(self.model.id), "is_public": False}
        assert self.client.post("/api/ontologies/", payload, format="json").status_code == 401
        with auth_as(42):
            response = self.client.post(
                "/api/ontologies/", payload, format="json", HTTP_AUTHORIZATION="Token tok"
            )
        assert response.status_code == 201 and response.json()["user_id"] == 42

        duplicate = {"name": "NewPers", "ontology_model_id": str(self.model.id), "is_public": True}
        with auth_as(42):
            response = self.client.post(
                "/api/ontologies/", duplicate, format="json", HTTP_AUTHORIZATION="Token tok"
            )
        assert response.status_code == 400

        bad_model = {"name": "BadModel", "ontology_model_id": str(self.old_model.id), "is_public": True}
        with auth_as(42):
            response = self.client.post(
                "/api/ontologies/", bad_model, format="json", HTTP_AUTHORIZATION="Token tok"
            )
        assert response.status_code == 400

    def test_public_mutations_and_elements_flow(self):
        ontology_id = self._create_public()["id"]
        # open ontology is editable without authentication
        response = self.client.post(
            f"/api/ontologies/{ontology_id}/elements/", {"type": "section", "label": "R"}, format="json"
        )
        assert response.status_code == 201
        root = response.json()

        response = self.client.post(
            f"/api/ontologies/{ontology_id}/elements/",
            {"type": "topic", "label": "T", "parent_id": root["id"]},
            format="json",
        )
        assert response.status_code == 201 and response.json()["warning"] is not None
        topic = response.json()

        response = self.client.patch(
            f"/api/ontologies/{ontology_id}/elements/{topic['id']}/",
            {"label": "T2"},
            format="json",
        )
        assert response.status_code == 200 and response.json()["label"] == "T2"

        response = self.client.post(
            f"/api/ontologies/{ontology_id}/elements/{topic['id']}/move/",
            {"parent_id": root["id"]},
            format="json",
        )
        assert response.status_code == 200 and response.json()["parent_id"] == root["id"]

        response = self.client.post(
            f"/api/ontologies/{ontology_id}/elements/{root['id']}/move/",
            {"parent_id": topic["id"]},
            format="json",
        )
        assert response.status_code == 400

        response = self.client.delete(f"/api/ontologies/{ontology_id}/elements/{root['id']}/")
        assert response.status_code == 204

        response = self.client.get(f"/api/ontologies/{ontology_id}/tree/")
        assert response.status_code == 200 and response.json()["tree"] == []

        response = self.client.delete(f"/api/ontologies/{ontology_id}/")
        assert response.status_code == 204

    def test_schema_endpoints(self):
        assert self.client.get("/api/schema/").status_code == 200
