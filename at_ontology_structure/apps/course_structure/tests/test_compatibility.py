from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from at_ontology.apps.ontology_model.models import OntologyModel
from at_ontology.apps.ontology_model.models import VertexType
from at_ontology_structure.apps.course_structure.compatibility import get_compatible_models
from at_ontology_structure.apps.course_structure.compatibility import get_model_compatibility_errors
from at_ontology_structure.apps.course_structure.compatibility import is_model_compatible

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class CompatibilityTest(TestCase):
    databases = {"default", "ontology"}

    @classmethod
    def setUpTestData(cls):
        call_command("load_ontology_model", file=str(FIXTURES / "normative-types.mdl.yaml"))
        call_command("load_ontology_model", file=str(FIXTURES / "old-applied-course-discipline-types.mdl.yaml"))
        call_command(
            "load_ontology_model",
            file=str(FIXTURES / "applied-course-discipline-types-v20_12_2026.mdl.yaml"),
        )
        cls.new_model = OntologyModel.objects.get(name="applied-course-discipline-types-v20_12_2026")
        cls.old_model = OntologyModel.objects.get(name="applied-course-discipline-types")

    async def test_new_model_is_compatible(self):
        assert await get_model_compatibility_errors(self.new_model) == []
        assert await is_model_compatible(self.new_model)
        compatible = await get_compatible_models()
        assert self.new_model in compatible

    async def test_old_model_missing_subtypes_is_incompatible(self):
        errors = await get_model_compatibility_errors(self.old_model)
        assert any("Section" in e for e in errors)
        assert any("Subtopic" in e for e in errors)
        compatible = await get_compatible_models()
        assert self.old_model not in compatible

    async def test_missing_property_is_reported(self):
        vt = await VertexType.objects.aget(
            ontology_model=self.new_model, name="CourceDiscipline.vertex_types.CourseElement"
        )
        await vt.properties.all().adelete()
        errors = await get_model_compatibility_errors(self.new_model)
        assert any("questions" in e for e in errors)
