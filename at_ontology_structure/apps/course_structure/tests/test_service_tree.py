from asgiref.sync import async_to_sync
from django.test import TestCase
from rest_framework.exceptions import NotAuthenticated
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ValidationError

from at_ontology.apps.ontology.models import Relationship
from at_ontology.apps.ontology.models import Vertex
from at_ontology_structure.apps.course_structure import service
from at_ontology_structure.apps.course_structure.tests.helpers import load_test_models


class TreeServiceTest(TestCase):
    databases = {"default", "ontology"}

    @classmethod
    def setUpTestData(cls):
        cls.model, _ = load_test_models()

    def setUp(self):
        self.ontology = async_to_sync(service.create_ontology)(
            {
                "name": f"Course-{self._testMethodName}",
                "ontology_model_id": str(self.model.id),
                "is_public": True,
            },
            user_id=1,
        )

    async def _node(self, type_code="section", label=None, parent_id=None, name=None, user_id=1):
        data = {"type": type_code, "label": label, "parent_id": parent_id}
        if name:
            data["name"] = name
        return await service.create_element(self.ontology["id"], data, user_id=user_id)

    async def test_tree_builds_and_warns_recommendations(self):
        root = await self._node("section", "Раздел 1")
        sub = await self._node("subsection", "Подраздел 1", root["id"])
        bad = await self._node("topic", "Тема прямо в разделе", root["id"])
        tree = await service.get_ontology_tree(self.ontology["id"], user_id=None)
        assert len(tree["tree"]) == 1
        root_node = tree["tree"][0]
        assert root_node["label"] == "Раздел 1"
        assert root_node["warning"] is None
        children = {c["label"]: c for c in root_node["children"]}
        assert children["Подраздел 1"]["warning"] is None
        assert children["Тема прямо в разделе"]["warning"] is not None
        assert bad["parent_id"] == root["id"]
        assert sub["parent_id"] == root["id"]

    async def test_flat_elements_list(self):
        root = await self._node("section", "Root")
        child = await self._node("subsection", "Child", root["id"])
        elements = await service.get_ontology_elements(self.ontology["id"], user_id=None)
        by_id = {element["id"]: element for element in elements}
        assert by_id[root["id"]]["parent_id"] is None
        assert by_id[child["id"]]["parent_id"] == root["id"]
        assert by_id[child["id"]]["type_label"] == "Подраздел"

    async def test_root_topic_warns(self):
        topic = await self._node("topic", "Корневая тема")
        assert topic["warning"] is not None
        tree = await service.get_ontology_tree(self.ontology["id"], user_id=None)
        assert tree["tree"][0]["warning"] is not None

    async def test_duplicate_name_and_invalid_type_rejected(self):
        await self._node("section", "A", name="unique_name")
        with self.assertRaises(ValidationError):
            await self._node("section", "B", name="unique_name")
        with self.assertRaises(ValidationError):
            await self._node("bogus", "C")

    async def test_move_and_cycle_protection(self):
        root = await self._node("section", "Root")
        sub = await self._node("subsection", "Sub", root["id"])
        topic = await self._node("topic", "Topic", sub["id"])
        moved = await service.move_element(
            self.ontology["id"], topic["id"], parent_id=root["id"], user_id=1
        )
        assert moved["parent_id"] == root["id"]
        assert moved["warning"] is not None
        with self.assertRaises(ValidationError):
            await service.move_element(self.ontology["id"], root["id"], parent_id=topic["id"], user_id=1)
        with self.assertRaises(ValidationError):
            await service.move_element(self.ontology["id"], root["id"], parent_id=root["id"], user_id=1)
        assert (
            await Relationship.objects.filter(
                ontology_id=self.ontology["id"], target_id=topic["id"]
            ).acount()
            == 1
        )

    async def test_move_to_root_and_update_element(self):
        root = await self._node("section", "Root")
        sub = await self._node("subsection", "Sub", root["id"])
        moved = await service.move_element(self.ontology["id"], sub["id"], parent_id=None, user_id=1)
        assert moved["parent_id"] is None
        updated = await service.update_element(
            self.ontology["id"], sub["id"], {"type": "topic", "label": "Тема"}, user_id=1
        )
        assert updated["type"] == "topic" and updated["label"] == "Тема"
        assert updated["warning"] is not None

    async def test_delete_subtree_and_access(self):
        root = await self._node("section", "Root")
        child = await self._node("subsection", "Child", root["id"])
        await self._node("topic", "Grand", child["id"])
        secret = await service.create_ontology(
            {"name": "Secret", "ontology_model_id": str(self.model.id), "is_public": False},
            user_id=42,
        )
        with self.assertRaises(NotFound):
            await service.get_ontology_tree(secret["id"], user_id=7)
        with self.assertRaises(NotAuthenticated):
            await service.create_element(secret["id"], {"type": "section", "label": "X"}, user_id=None)
        await service.delete_element(self.ontology["id"], root["id"], user_id=1)
        assert await Vertex.objects.filter(ontology_id=self.ontology["id"]).acount() == 0

    async def test_malformed_multiple_parents_and_cycle_are_handled(self):
        a = await self._node("section", "A")
        b = await self._node("topic", "B", a["id"])
        c = await self._node("subsection", "C")
        from at_ontology.apps.ontology_model.models import RelationshipType

        rel_type = await RelationshipType.objects.aget(
            ontology_model=self.model, name="CourceDiscipline.relationship_types.Hierarchy"
        )
        await Relationship.objects.acreate(
            name="extra_parent",
            ontology_id=self.ontology["id"],
            type=rel_type,
            source_id=c["id"],
            target_id=b["id"],
        )
        await Relationship.objects.acreate(
            name="cycle",
            ontology_id=self.ontology["id"],
            type=rel_type,
            source_id=b["id"],
            target_id=a["id"],
        )
        result = await service.get_ontology_tree(self.ontology["id"], user_id=None)
        all_nodes = []

        def walk(nodes):
            for node in nodes:
                all_nodes.append(node)
                walk(node["children"])

        walk(result["tree"])
        assert {node["id"] for node in all_nodes} == {a["id"], b["id"], c["id"]}
        assert any(
            "родител" in (node["warning"] or "") or "цикл" in (node["warning"] or "")
            for node in all_nodes
        )
