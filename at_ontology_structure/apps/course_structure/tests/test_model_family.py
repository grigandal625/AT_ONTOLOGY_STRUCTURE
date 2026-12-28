import uuid

from django.test import TestCase
from rest_framework.exceptions import ValidationError

from at_ontology.apps.ontology.models import Ontology
from at_ontology.apps.ontology.models import Vertex
from at_ontology.apps.ontology_model.models import OntologyModel
from at_ontology.apps.ontology_model.models import VertexType
from at_ontology_structure.apps.course_structure import service
from at_ontology_structure.apps.course_structure.compatibility import (
    get_model_compatibility_errors,
)
from at_ontology_structure.apps.course_structure.tests.helpers import load_test_models


class ModelFamilyStructureTest(TestCase):
    databases = {"default", "ontology"}

    @classmethod
    def setUpTestData(cls):
        cls.model, cls.old_model = load_test_models()
        cls.child_model = OntologyModel.objects.create(
            name="family-child-course-model"
        )
        cls.child_model.imports.add(cls.model)

    async def _create_ontology(self, name, model=None):
        return await service.create_ontology(
            {
                "name": name,
                "ontology_model_id": str((model or self.child_model).id),
                "is_public": True,
            },
            user_id=None,
        )

    async def test_compatibility_uses_model_family(self):
        assert await get_model_compatibility_errors(self.child_model) == []

    async def test_model_type_option_endpoints_use_family(self):
        vertex_names = await service.get_model_vertex_type_names(self.child_model.id)
        assert "CourceDiscipline.vertex_types.CourseElement" in vertex_names
        assert "CourceDiscipline.vertex_types.Section" in vertex_names
        relationship_names = await service.get_model_relationship_type_names(
            self.child_model.id
        )
        assert "CourceDiscipline.relationship_types.Hierarchy" in relationship_names
        property_names = await service.get_model_type_property_names(
            self.child_model.id, "CourceDiscipline.vertex_types.CourseElement"
        )
        assert "questions" in property_names

    async def test_tree_and_elements_use_types_from_imported_model(self):
        ontology = await self._create_ontology("family-tree-ontology")
        section = await service.create_element(
            ontology["id"],
            {"type": "section", "label": "Раздел"},
            user_id=None,
        )
        assert section["type"] == "section"
        tree = await service.get_ontology_tree(ontology["id"], user_id=None)
        assert len(tree["tree"]) == 1
        assert tree["tree"][0]["id"] == section["id"]
        elements = await service.get_ontology_elements(ontology["id"], user_id=None)
        assert [item["id"] for item in elements] == [section["id"]]

        stored = await service.get_element_by_id(section["id"])
        serialized = await service.serialize_element_instance(stored)
        assert serialized["id"] == section["id"]
        assert serialized["type"] == "section"

    async def test_ontology_list_filter_uses_family_of_selected_model(self):
        ontology = await self._create_ontology("family-list-ontology")
        by_base_model = await service.list_ontologies_data(
            user_id=None, model_names=[self.model.name]
        )
        assert ontology["id"] in {
            item["id"] for item in by_base_model["public"]
        }
        by_child_model = await service.list_ontologies_data(
            user_id=None, model_names=[self.child_model.name]
        )
        assert ontology["id"] in {
            item["id"] for item in by_child_model["public"]
        }

    async def test_elements_count_ignores_foreign_model_types(self):
        ontology = await self._create_ontology(
            f"family-count-ontology-{uuid.uuid4().hex[:8]}"
        )
        await service.create_element(
            ontology["id"],
            {"type": "section", "label": "Своя вершина"},
            user_id=None,
        )
        foreign_model = await OntologyModel.objects.acreate(
            name=f"family-foreign-model-{uuid.uuid4().hex[:8]}"
        )
        foreign_type = await VertexType.objects.acreate(
            ontology_model=foreign_model,
            name="CourceDiscipline.vertex_types.Section",
        )
        foreign_vertex = await Vertex.objects.acreate(
            ontology_id=ontology["id"],
            type=foreign_type,
            name="foreign-vertex",
        )
        assert foreign_vertex.pk is not None

        from at_ontology.apps.ontology.models import Ontology as OntologyModelClass

        loaded = await OntologyModelClass.objects.aget(pk=ontology["id"])
        data = await service.serialize_ontology(
            loaded, with_elements_count=True
        )
        assert data["elements_count"] == 1

    async def test_update_and_move_use_family_types(self):
        ontology = await self._create_ontology(
            f"family-move-ontology-{uuid.uuid4().hex[:8]}"
        )
        root = await service.create_element(
            ontology["id"], {"type": "section", "label": "Root"}, user_id=None
        )
        child = await service.create_element(
            ontology["id"],
            {"type": "subsection", "label": "Child", "parent_id": root["id"]},
            user_id=None,
        )
        updated = await service.update_element(
            ontology["id"],
            child["id"],
            {"type": "topic", "label": "Updated"},
            user_id=None,
        )
        assert updated["type"] == "topic"
        moved = await service.move_element(
            ontology["id"], child["id"], parent_id=None, user_id=None
        )
        assert moved["parent_id"] is None
        await service.delete_element(ontology["id"], root["id"], user_id=None)
        assert await Vertex.objects.filter(ontology_id=ontology["id"]).acount() == 1

    async def test_missing_required_family_type_still_reports_error(self):
        broken_model = await OntologyModel.objects.acreate(
            name=f"family-broken-{uuid.uuid4().hex[:8]}"
        )
        errors = await get_model_compatibility_errors(broken_model)
        assert errors
        with self.assertRaises(ValidationError):
            await self._create_ontology(
                f"family-broken-ontology-{uuid.uuid4().hex[:8]}",
                model=broken_model,
            )
        assert not await Ontology.objects.filter(
            name__startswith="family-broken-ontology-"
        ).aexists()
