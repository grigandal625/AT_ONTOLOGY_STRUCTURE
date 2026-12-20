from django.test import TestCase
from rest_framework.exceptions import NotAuthenticated
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ValidationError

from at_ontology.apps.ontology.models import Ontology
from at_ontology_structure.apps.course_structure import service
from at_ontology_structure.apps.course_structure.tests.helpers import load_test_models


class OntologyServiceTest(TestCase):
    databases = {"default", "ontology"}

    @classmethod
    def setUpTestData(cls):
        cls.model, cls.old_model = load_test_models()

    async def _create(self, name="Course 1", user_id=None, is_public=True, model=None):
        return await service.create_ontology(
            {
                "name": name,
                "label": name,
                "ontology_model_id": str((model or self.model).id),
                "is_public": is_public,
            },
            user_id=user_id,
        )

    async def test_list_models_reports_compatibility(self):
        data = {m["name"]: m for m in await service.list_models_data()}
        assert data["applied-course-discipline-types-v20_12_2026"]["compatible"] is True
        assert data["applied-course-discipline-types"]["compatible"] is False

    async def test_create_public_and_personal(self):
        pub = await self._create("Public", user_id=None, is_public=True)
        assert pub["user_id"] is None
        with self.assertRaises(NotAuthenticated):
            await self._create("PersonalNoAuth", user_id=None, is_public=False)
        pers = await self._create("Personal", user_id=42, is_public=False)
        assert pers["user_id"] == 42
        assert await Ontology.objects.filter(pk=pers["id"]).filter(imports__pk=self.model.pk).aexists()

    async def test_create_rejects_incompatible_model_and_duplicate_name(self):
        with self.assertRaises(ValidationError):
            await self._create("Bad", model=self.old_model)
        await self._create("Dup")
        with self.assertRaises(ValidationError):
            await self._create("Dup")

    async def test_list_separates_public_and_personal_and_filters_models(self):
        await self._create("Public", user_id=None, is_public=True)
        await self._create("Mine", user_id=42, is_public=False)
        await self._create("Other", user_id=7, is_public=False)
        result = await service.list_ontologies_data(user_id=42, model_names=[self.model.name])
        assert [o["name"] for o in result["public"]] == ["Public"]
        assert [o["name"] for o in result["personal"]] == ["Mine"]
        anon = await service.list_ontologies_data(user_id=None, model_names=[self.model.name])
        assert [o["name"] for o in anon["public"]] == ["Public"]
        assert anon["personal"] == []

    async def test_access_rules(self):
        pub = await self._create("Public")
        mine = await self._create("Mine", user_id=42, is_public=False)
        with self.assertRaises(NotFound):
            await service.get_ontology_detail(mine["id"], user_id=7)
        with self.assertRaises(NotFound):
            await service.get_ontology_detail(mine["id"], user_id=None)
        assert (await service.get_ontology_detail(mine["id"], user_id=42))["id"] == mine["id"]
        with self.assertRaises(NotAuthenticated):
            await service.delete_ontology(mine["id"], user_id=None)
        with self.assertRaises(NotFound):
            await service.delete_ontology(mine["id"], user_id=7)
        # open ontology can be deleted without authentication
        await service.delete_ontology(pub["id"], user_id=None)
        await service.delete_ontology(mine["id"], user_id=42)
