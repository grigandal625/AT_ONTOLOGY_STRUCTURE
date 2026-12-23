import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from at_ontology.apps.ontology_model.models import OntologyModel
from at_ontology_structure.apps.course_structure.models import OntologyModelSettings
from at_ontology_structure.core.startup import (
    DEFAULT_SUPERUSER_PASSWORD,
    DEFAULT_SUPERUSER_USERNAME,
    prepare_environment,
)


class StartupTest(TestCase):
    databases = {"default", "ontology"}

    def test_prepare_environment_creates_standard_data_and_is_idempotent(self):
        first = prepare_environment()
        assert "normative-types" in first["models"]
        assert "applied-course-discipline-types-v20_12_2026" in first["models"]
        assert "applied-course-discipline-types-v20_12_2026" in first["settings"]
        assert OntologyModel.objects.filter(name="normative-types").exists()
        settings = OntologyModelSettings.objects.get(
            ontology_model_name="applied-course-discipline-types-v20_12_2026"
        )
        assert settings.course_element_type_name == "CourceDiscipline.vertex_types.CourseElement"
        assert settings.section_type_name == "CourceDiscipline.vertex_types.Section"
        assert settings.subsection_type_name == "CourceDiscipline.vertex_types.Subsection"
        assert settings.topic_type_name == "CourceDiscipline.vertex_types.Topic"
        assert settings.subtopic_type_name == "CourceDiscipline.vertex_types.Subtopic"
        assert settings.competence_type_name == "CourceDiscipline.vertex_types.Competence"
        assert settings.hierarchy_relationship_type_name == "CourceDiscipline.relationship_types.Hierarchy"
        assert settings.section_question_field_name == "questions"
        assert settings.competence_code_field_name == "code"
        assert settings.competence_description_field_name == "description"
        assert settings.competence_to_element_weight_field_name == "weight"

        User = get_user_model()
        user = User.objects.get(username=DEFAULT_SUPERUSER_USERNAME)
        assert user.is_superuser
        assert user.check_password(DEFAULT_SUPERUSER_PASSWORD)

        second = prepare_environment()
        assert second["models"] == []
        assert second["settings"] == []
        assert User.objects.filter(username=DEFAULT_SUPERUSER_USERNAME).count() == 1

    def test_prepare_environment_updates_existing_superuser_from_env(self):
        User = get_user_model()
        User.objects.create_superuser(
            username="admin", email="old@example.com", password="old-password"
        )
        with patch.dict(
            os.environ,
            {
                "DJANGO_SUPERUSER_USERNAME": "admin",
                "DJANGO_SUPERUSER_EMAIL": "new@example.com",
                "DJANGO_SUPERUSER_PASSWORD": "new-password",
            },
        ):
            prepare_environment()
        user = User.objects.get(username="admin")
        assert user.email == "new@example.com"
        assert user.check_password("new-password")
        assert user.is_superuser
