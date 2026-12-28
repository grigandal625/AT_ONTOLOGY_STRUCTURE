from at_ontology.apps.ontology.models import Ontology
from at_ontology.apps.ontology_model.family import (
    find_relationship_type_in_family,
)
from at_ontology.apps.ontology_model.family import find_vertex_type_in_family
from at_ontology.apps.ontology_model.family import model_family_ids
from at_ontology.apps.ontology_model.models import DataType
from at_ontology.apps.ontology_model.models import OntologyModel
from at_ontology.apps.ontology_model.models import RelationshipType
from at_ontology.apps.ontology_model.models import VertexType
from at_ontology_structure.apps.course_structure.enums import CourseElementType
from at_ontology_structure.apps.course_structure.enums import DEFAULT_MODEL_SETTINGS
from at_ontology_structure.apps.course_structure.enums import VERTEX_ROLE_QUESTION_FIELD_KEYS
from at_ontology_structure.apps.course_structure.enums import VERTEX_ROLE_SETTINGS_KEYS
from at_ontology_structure.apps.course_structure.models import OntologyModelSettings

VERTEX_TYPE_ROLE_SETTINGS_KEYS = (
    "course_element_type_name",
    "section_type_name",
    "subsection_type_name",
    "topic_type_name",
    "subtopic_type_name",
    "competence_type_name",
)

RELATIONSHIP_TYPE_ROLE_SETTINGS_KEYS = (
    "hierarchy_relationship_type_name",
    "agregation_relationship_type_name",
    "association_relationship_type_name",
    "weak_relationship_type_name",
    "competence_hierarchy_relationship_type_name",
    "competence_to_element_relationship_type_name",
)

REQUIRED_DATA_TYPES = ("CourceDiscipline.data_types.Question",)


def default_model_settings() -> dict:
    return dict(DEFAULT_MODEL_SETTINGS)


async def get_effective_settings(ontology_model_name: str) -> dict:
    settings = await OntologyModelSettings.objects.filter(ontology_model_name=ontology_model_name).afirst()
    result = default_model_settings()
    result["ontology_model_name"] = ontology_model_name
    if settings is not None:
        for field_name in DEFAULT_MODEL_SETTINGS:
            result[field_name] = getattr(settings, field_name)
    return result


async def get_property_names_with_ancestors(type_obj) -> set[str]:
    names: set[str] = set()
    visited: set = set()
    current = type_obj
    model_class = type(type_obj)
    while current is not None and current.pk not in visited:
        visited.add(current.pk)
        async for property_name in current.properties.values_list("name", flat=True):
            names.add(property_name)
        if current.derived_from_id is None:
            break
        current = await model_class.objects.aget(pk=current.derived_from_id)
    return names


async def get_type_property_names(ontology_model: OntologyModel, type_name: str) -> list[str]:
    type_obj = await find_vertex_type_in_family(ontology_model.id, type_name)
    if type_obj is None:
        type_obj = await find_relationship_type_in_family(
            ontology_model.id, type_name
        )
    if type_obj is None:
        return []
    return sorted(await get_property_names_with_ancestors(type_obj))


async def _check_properties(ontology_model: OntologyModel, type_name: str, property_names, errors: list[str]):
    if not property_names:
        return
    type_obj = await find_vertex_type_in_family(ontology_model.id, type_name)
    if type_obj is None:
        type_obj = await find_relationship_type_in_family(
            ontology_model.id, type_name
        )
    if type_obj is None:
        return
    available = await get_property_names_with_ancestors(type_obj)
    for property_name in property_names:
        if property_name not in available:
            errors.append(f"Не найдено свойство {property_name} у типа {type_name}")


async def get_model_compatibility_errors(ontology_model: OntologyModel) -> list[str]:
    errors: list[str] = []
    settings = await get_effective_settings(ontology_model.name)
    family_ids = await model_family_ids(ontology_model.id)

    required_vertex_types = list(
        dict.fromkeys(
            settings[key] for key in VERTEX_TYPE_ROLE_SETTINGS_KEYS if settings.get(key)
        )
    )
    found_vertex_types = set()
    async for name in VertexType.objects.filter(
        ontology_model_id__in=family_ids, name__in=required_vertex_types
    ).values_list("name", flat=True):
        found_vertex_types.add(name)
    for type_name in required_vertex_types:
        if type_name not in found_vertex_types:
            errors.append(f"Не найден тип вершины: {type_name}")

    required_relationship_types = list(
        dict.fromkeys(
            settings[key] for key in RELATIONSHIP_TYPE_ROLE_SETTINGS_KEYS if settings.get(key)
        )
    )
    found_relationship_types = set()
    async for name in RelationshipType.objects.filter(
        ontology_model_id__in=family_ids, name__in=required_relationship_types
    ).values_list("name", flat=True):
        found_relationship_types.add(name)
    for type_name in required_relationship_types:
        if type_name not in found_relationship_types:
            errors.append(f"Не найден тип связи: {type_name}")

    found_data_types = set()
    async for name in DataType.objects.filter(
        ontology_model_id__in=family_ids, name__in=REQUIRED_DATA_TYPES
    ).values_list("name", flat=True):
        found_data_types.add(name)
    for type_name in REQUIRED_DATA_TYPES:
        if type_name not in found_data_types:
            errors.append(f"Не найден тип данных: {type_name}")

    for type_code in (
        CourseElementType.SECTION,
        CourseElementType.SUBSECTION,
        CourseElementType.TOPIC,
        CourseElementType.SUBTOPIC,
    ):
        vertex_type_name = settings[VERTEX_ROLE_SETTINGS_KEYS[type_code]]
        field_name = settings[VERTEX_ROLE_QUESTION_FIELD_KEYS[type_code]]
        await _check_properties(ontology_model, vertex_type_name, [field_name], errors)

    await _check_properties(
        ontology_model,
        settings["competence_type_name"],
        [settings["competence_code_field_name"], settings["competence_description_field_name"]],
        errors,
    )
    await _check_properties(
        ontology_model,
        settings["competence_to_element_relationship_type_name"],
        [settings["competence_to_element_weight_field_name"]],
        errors,
    )

    return errors


async def is_model_compatible(ontology_model: OntologyModel) -> bool:
    return not await get_model_compatibility_errors(ontology_model)


async def get_compatible_models() -> list[OntologyModel]:
    result = []
    async for model in OntologyModel.objects.all().order_by("name"):
        if await is_model_compatible(model):
            result.append(model)
    return result


async def find_course_model_for_ontology(ontology: Ontology) -> OntologyModel | None:
    candidates = []
    async for model in ontology.imports.all():
        if await is_model_compatible(model):
            candidates.append(model)
    if not candidates:
        return None
    return sorted(candidates, key=lambda model: model.name, reverse=True)[0]
