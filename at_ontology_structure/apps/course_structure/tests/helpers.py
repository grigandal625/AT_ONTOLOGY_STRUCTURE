from contextlib import contextmanager
from pathlib import Path
from unittest.mock import AsyncMock
from unittest.mock import patch

from django.core.management import call_command

from at_ontology.apps.ontology_model.models import OntologyModel

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load_test_models():
    call_command("load_ontology_model", file=str(FIXTURES / "normative-types.mdl.yaml"))
    call_command("load_ontology_model", file=str(FIXTURES / "old-applied-course-discipline-types.mdl.yaml"))
    call_command(
        "load_ontology_model",
        file=str(FIXTURES / "applied-course-discipline-types-v20_12_2026.mdl.yaml"),
    )
    return (
        OntologyModel.objects.get(name="applied-course-discipline-types-v20_12_2026"),
        OntologyModel.objects.get(name="applied-course-discipline-types"),
    )


@contextmanager
def auth_as(user_id: int, *, is_superuser: bool = False, username: str = "test"):
    from at_ontology_structure.apps.course_structure import auth

    fake_component = object()
    user_data = {"id": user_id, "username": username, "is_superuser": is_superuser}
    with patch.object(auth, "get_component_from_request", return_value=fake_component), patch.object(
        auth, "verify_token_with_component", new=AsyncMock(return_value=user_id)
    ), patch.object(
        auth, "get_user_data_with_component", new=AsyncMock(return_value=user_data)
    ):
        yield
