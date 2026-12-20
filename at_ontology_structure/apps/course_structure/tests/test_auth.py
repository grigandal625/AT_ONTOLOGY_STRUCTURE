import asyncio
from unittest.mock import AsyncMock

from django.test import SimpleTestCase
from rest_framework.exceptions import AuthenticationFailed

from at_ontology_structure.apps.course_structure import auth
from at_ontology_structure.apps.course_structure.exceptions import ServiceUnavailable


class VerifyTokenTest(SimpleTestCase):
    def test_verify_calls_auth_worker(self):
        component = AsyncMock()
        component.check_external_registered = AsyncMock(return_value=True)
        component.exec_external_method = AsyncMock(return_value=42)
        user_id = asyncio.run(auth.verify_token_with_component(component, "tok"))
        assert user_id == 42
        component.exec_external_method.assert_awaited_once_with(
            reciever="AuthWorker", methode_name="verify_token", method_args={"token": "tok"}
        )

    def test_invalid_token_raises_401(self):
        component = AsyncMock()
        component.check_external_registered = AsyncMock(return_value=True)
        component.exec_external_method = AsyncMock(side_effect=Exception("Invalid token"))
        with self.assertRaises(AuthenticationFailed):
            asyncio.run(auth.verify_token_with_component(component, "bad"))

    def test_auth_worker_unavailable_raises_503(self):
        component = AsyncMock()
        component.check_external_registered = AsyncMock(return_value=False)
        with self.assertRaises(ServiceUnavailable):
            asyncio.run(auth.verify_token_with_component(component, "tok"))

    def test_get_user_data_calls_me_with_token(self):
        component = AsyncMock()
        component.exec_external_method = AsyncMock(return_value={"username": "u", "is_superuser": True})
        data = asyncio.run(auth.get_user_data_with_component(component, "tok"))
        assert data["is_superuser"] is True
        component.exec_external_method.assert_awaited_once_with(
            reciever="AuthWorker", methode_name="me", method_args={}, auth_token="tok"
        )
