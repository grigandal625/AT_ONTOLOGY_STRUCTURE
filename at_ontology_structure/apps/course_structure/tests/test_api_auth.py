from unittest.mock import AsyncMock

from asgiref.sync import async_to_sync
from unittest.mock import patch

from django.test import TestCase
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIClient

from at_ontology_structure.apps.course_structure import service
from at_ontology_structure.apps.course_structure.exceptions import ServiceUnavailable
from at_ontology_structure.apps.course_structure.tests.helpers import load_test_models


class APIAuthTestCase(TestCase):
    databases = {"default", "ontology"}

    @classmethod
    def setUpTestData(cls):
        cls.model, _ = load_test_models()

    def setUp(self):
        self.client = APIClient()

    def _create_personal(self, name="Personal", user_id=42):
        return async_to_sync(service.create_ontology)(
            {"name": name, "ontology_model_id": str(self.model.id), "is_public": False},
            user_id=user_id,
        )

    def test_invalid_token_returns_401(self):
        with patch(
            "at_ontology_structure.apps.course_structure.auth.get_component_from_request",
            return_value=object(),
        ), patch(
            "at_ontology_structure.apps.course_structure.auth.verify_token_with_component",
            new=AsyncMock(side_effect=AuthenticationFailed("bad")),
        ):
            response = self.client.get("/api/ontologies/", HTTP_AUTHORIZATION="Token bad")
        assert response.status_code == 401

    def test_auth_worker_unavailable_returns_503(self):
        with patch(
            "at_ontology_structure.apps.course_structure.auth.get_component_from_request",
            return_value=object(),
        ), patch(
            "at_ontology_structure.apps.course_structure.auth.verify_token_with_component",
            new=AsyncMock(side_effect=ServiceUnavailable()),
        ):
            response = self.client.get("/api/ontologies/", HTTP_AUTHORIZATION="Token tok")
        assert response.status_code == 503

    def test_personal_ontology_is_hidden_without_token_or_other_user(self):
        personal = self._create_personal()
        assert self.client.get(f"/api/ontologies/{personal['id']}/").status_code == 404
        with self.assertPatchedUser(7):
            assert (
                self.client.get(
                    f"/api/ontologies/{personal['id']}/", HTTP_AUTHORIZATION="Token tok"
                ).status_code
                == 404
            )
        with self.assertPatchedUser(42):
            assert (
                self.client.get(
                    f"/api/ontologies/{personal['id']}/tree/", HTTP_AUTHORIZATION="Token tok"
                ).status_code
                == 200
            )
            assert (
                self.client.delete(
                    f"/api/ontologies/{personal['id']}/", HTTP_AUTHORIZATION="Token tok"
                ).status_code
                == 204
            )

    def assertPatchedUser(self, user_id):
        from at_ontology_structure.apps.course_structure.tests.helpers import auth_as

        return auth_as(user_id)
