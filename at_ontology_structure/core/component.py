from at_queue.core.at_component import ATComponent
from at_queue.utils.decorators import component_method

from at_ontology_structure.apps.course_structure import service
from at_ontology_structure.apps.course_structure.auth import verify_token_with_component


class ATOntologyStructure(ATComponent):
    async def _resolve_user_id(self, auth_token: str | None) -> int | None:
        if not auth_token:
            return None
        return await verify_token_with_component(self, auth_token)

    @component_method
    async def list_ontology_models(self, auth_token: str = None) -> list[dict]:
        await self._resolve_user_id(auth_token)
        return await service.list_models_data()

    @component_method
    async def list_ontologies(self, model_names: list[str] = None, auth_token: str = None) -> dict:
        user_id = await self._resolve_user_id(auth_token)
        return await service.list_ontologies_data(user_id=user_id, model_names=model_names)

    @component_method
    async def get_course_structure(self, ontology_id: str, auth_token: str = None) -> list[dict]:
        user_id = await self._resolve_user_id(auth_token)
        tree_data = await service.get_ontology_tree(ontology_id, user_id)
        return tree_data["tree"]

    @component_method
    async def get_course_elements(self, ontology_id: str, auth_token: str = None) -> list[dict]:
        user_id = await self._resolve_user_id(auth_token)
        return await service.get_ontology_elements(ontology_id, user_id)
