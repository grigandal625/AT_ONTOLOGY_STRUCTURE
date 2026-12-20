import asyncio
from unittest.mock import AsyncMock
from unittest.mock import patch

from asgiref.sync import async_to_sync
from at_queue.core.session import ConnectionParameters
from django.test import TransactionTestCase
from rest_framework.exceptions import AuthenticationFailed

from at_ontology_structure.apps.course_structure import service
from at_ontology_structure.apps.course_structure.exceptions import ServiceUnavailable
from at_ontology_structure.apps.course_structure.tests.helpers import load_test_models
from at_ontology_structure.core.component import ATOntologyStructure


class ComponentMethodsTest(TransactionTestCase):
    databases = {"default", "ontology"}

    def setUp(self):
        self.model, _ = load_test_models()

    def _run(self, coro_fn):
        async def runner():
            component = ATOntologyStructure(ConnectionParameters())
            return await coro_fn(component)

        return asyncio.run(runner())

    def test_public_methods_without_token(self):
        async def scenario(component):
            models = await component.list_ontology_models()
            assert any(
                model["name"] == "applied-course-discipline-types-v20_12_2026" for model in models
            )
            result = await component.list_ontologies(
                model_names=["applied-course-discipline-types-v20_12_2026"]
            )
            assert result == {"public": [], "personal": []}

        self._run(scenario)

    def test_token_is_verified_and_used_for_personal_access(self):
        ontology = async_to_sync(service.create_ontology)(
            {"name": "CompCourse", "ontology_model_id": str(self.model.id), "is_public": False},
            user_id=42,
        )

        async def scenario(component):
            with patch.object(
                component, "check_external_registered", new=AsyncMock(return_value=True)
            ), patch.object(
                component, "exec_external_method", new=AsyncMock(return_value=42)
            ) as exec_mock:
                result = await component.list_ontologies(auth_token="tok")
                assert [item["id"] for item in result["personal"]] == [ontology["id"]]
                exec_mock.assert_awaited_once_with(
                    reciever="AuthWorker", methode_name="verify_token", method_args={"token": "tok"}
                )
                tree = await component.get_course_structure(ontology["id"], auth_token="tok")
                assert tree == []
                elements = await component.get_course_elements(ontology["id"], auth_token="tok")
                assert elements == []

        self._run(scenario)

    def test_invalid_token_propagates_authentication_failed(self):
        async def scenario(component):
            with patch.object(
                component, "check_external_registered", new=AsyncMock(return_value=True)
            ), patch.object(
                component,
                "exec_external_method",
                new=AsyncMock(side_effect=Exception("Invalid token")),
            ):
                with self.assertRaises(AuthenticationFailed):
                    await component.list_ontologies(auth_token="bad")

        self._run(scenario)

    def test_missing_auth_worker_raises_service_unavailable(self):
        async def scenario(component):
            with patch.object(
                component, "check_external_registered", new=AsyncMock(return_value=False)
            ):
                with self.assertRaises(ServiceUnavailable):
                    await component.list_ontologies(auth_token="tok")

        self._run(scenario)
