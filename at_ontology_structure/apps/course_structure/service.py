import os
import uuid

from django.db import IntegrityError
from django.db.models import Q
from rest_framework.exceptions import NotAuthenticated
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ValidationError

from at_ontology.apps.ontology.models import Ontology
from at_ontology.apps.ontology.models import Relationship
from at_ontology.apps.ontology.models import Vertex
from at_ontology.apps.ontology_model.family import (
    find_relationship_type_in_family,
)
from at_ontology.apps.ontology_model.family import find_vertex_type_in_family
from at_ontology.apps.ontology_model.family import (
    get_family_relationship_type_names,
)
from at_ontology.apps.ontology_model.family import get_family_vertex_type_names
from at_ontology.apps.ontology_model.family import model_importer_family_ids
from at_ontology.apps.ontology_model.family import ontology_model_ids
from at_ontology.apps.ontology_model.models import OntologyModel
from at_ontology.apps.ontology_model.models import RelationshipType
from at_ontology.apps.ontology_model.models import VertexType
from at_ontology_structure.apps.course_structure.compatibility import find_course_model_for_ontology
from at_ontology_structure.apps.course_structure.compatibility import get_compatible_models
from at_ontology_structure.apps.course_structure.compatibility import get_effective_settings
from at_ontology_structure.apps.course_structure.compatibility import get_property_names_with_ancestors
from at_ontology_structure.apps.course_structure.compatibility import get_model_compatibility_errors
from at_ontology_structure.apps.course_structure.enums import CourseElementType
from at_ontology_structure.apps.course_structure.enums import hierarchy_warning
from at_ontology_structure.apps.course_structure.enums import TYPE_LABEL
from at_ontology_structure.apps.course_structure.enums import TYPE_TO_VERTEX_NAME
from at_ontology_structure.apps.course_structure.enums import VERTEX_ROLE_SETTINGS_KEYS
from at_ontology_structure.apps.course_structure.exceptions import Conflict



def _tree_type_names(settings: dict) -> set[str]:
    return {settings[VERTEX_ROLE_SETTINGS_KEYS[code]] for code in CourseElementType}


async def _resolve_tree_type_ids(
    ontology_model: OntologyModel, settings: dict
) -> set:
    type_ids = set()
    for type_name in _tree_type_names(settings):
        vertex_type = await find_vertex_type_in_family(
            ontology_model.id, type_name
        )
        if vertex_type is not None:
            type_ids.add(vertex_type.id)
    return type_ids


def _type_code_by_type_id(types_by_code: dict) -> dict:
    return {
        vertex_type.id: code for code, vertex_type in types_by_code.items()
    }


async def _ontologies_for_models(models: list[OntologyModel]):
    allowed_model_ids = set()
    for model in models:
        allowed_model_ids |= await model_importer_family_ids(model.id)
    return (
        Ontology.objects.filter(imports__id__in=allowed_model_ids)
        .distinct()
        .order_by("name")
    )


def _type_code_for_name(settings: dict, type_name: str) -> CourseElementType:
    for code in (
        CourseElementType.SECTION,
        CourseElementType.SUBSECTION,
        CourseElementType.TOPIC,
        CourseElementType.SUBTOPIC,
    ):
        if settings[VERTEX_ROLE_SETTINGS_KEYS[code]] == type_name:
            return code
    raise Conflict(f"Тип вершины {type_name} не настроен как элемент курса")


async def serialize_ontology(ontology: Ontology, *, ontology_model_id=None, with_elements_count=False) -> dict:
    result = {
        "id": str(ontology.id),
        "name": ontology.name,
        "label": ontology.label,
        "description": ontology.description,
        "user_id": ontology.user_id,
    }
    if with_elements_count:
        ontology_model = await find_course_model_for_ontology(ontology)
        if ontology_model is not None:
            settings = await get_effective_settings(ontology_model.name)
            type_ids = await _resolve_tree_type_ids(ontology_model, settings)
            result["elements_count"] = await Vertex.objects.filter(
                ontology=ontology, type_id__in=type_ids
            ).acount()
        else:
            type_names = set(TYPE_TO_VERTEX_NAME.values())
            family_ids = await ontology_model_ids(ontology.id)
            result["elements_count"] = await Vertex.objects.filter(
                ontology=ontology,
                type__ontology_model_id__in=family_ids,
                type__name__in=type_names,
            ).acount()
    if ontology_model_id is not None:
        result["ontology_model_id"] = str(ontology_model_id)
    return result


async def list_models_data() -> list[dict]:
    result = []
    async for ontology_model in OntologyModel.objects.all().order_by("name"):
        errors = await get_model_compatibility_errors(ontology_model)
        result.append(
            {
                "id": str(ontology_model.id),
                "name": ontology_model.name,
                "label": ontology_model.label,
                "description": ontology_model.description,
                "compatible": not errors,
                "errors": errors,
            }
        )
    return result


def _parse_uuid(value, field="models"):
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValidationError({field: "Некорректный идентификатор"}) from exc


async def _resolve_filter_models(model_ids=None, model_names=None) -> list[OntologyModel]:
    if model_ids is None and model_names is None:
        env_names = [
            name.strip()
            for name in os.getenv("AT_ONTOLOGY_STRUCTURE_DEFAULT_MODELS", "").split(",")
            if name.strip()
        ]
        if not env_names:
            return await get_compatible_models()
        model_names = env_names

    models = []
    if model_ids is not None:
        ids = {_parse_uuid(value) for value in model_ids}
        async for ontology_model in OntologyModel.objects.filter(pk__in=ids):
            models.append(ontology_model)
        if len(models) != len(ids):
            raise ValidationError({"models": "Модель онтологии не найдена"})
    elif model_names is not None:
        names = {str(value) for value in model_names}
        async for ontology_model in OntologyModel.objects.filter(name__in=names):
            models.append(ontology_model)
        if len(models) != len(names):
            raise ValidationError({"models": "Модель онтологии не найдена"})

    return sorted(models, key=lambda model: model.name)


async def get_ontology_querysets(user_id: int | None, model_ids=None, model_names=None):
    models = await _resolve_filter_models(model_ids=model_ids, model_names=model_names)
    if not models:
        return Ontology.objects.none(), Ontology.objects.none()
    base = await _ontologies_for_models(models)
    public = base.filter(user_id__isnull=True)
    personal = base.filter(user_id=user_id) if user_id is not None else Ontology.objects.none()
    return public, personal


async def serialize_ontology_for_api(ontology: Ontology) -> dict:
    ontology_model = await ontology.imports.all().order_by("name").afirst()
    return await serialize_ontology(
        ontology,
        ontology_model_id=ontology_model.id if ontology_model is not None else None,
        with_elements_count=True,
    )


def get_accessible_ontologies_queryset(user_id: int | None):
    queryset = Ontology.objects.all()
    if user_id is None:
        return queryset.filter(user_id__isnull=True)
    return queryset.filter(Q(user_id__isnull=True) | Q(user_id=user_id))


async def get_accessible_element_queryset(ontology_id, user_id: int | None):
    ontology = await _get_ontology_or_404(ontology_id)
    _check_read_access(ontology, user_id)
    ontology_model = await _get_course_model(ontology)
    settings = await get_effective_settings(ontology_model.name)
    type_ids = await _resolve_tree_type_ids(ontology_model, settings)
    return Vertex.objects.filter(
        ontology=ontology,
        type_id__in=type_ids,
    ).select_related("type", "type__ontology_model", "ontology")


async def list_ontologies_data(user_id: int | None, model_ids=None, model_names=None) -> dict:
    models = await _resolve_filter_models(model_ids=model_ids, model_names=model_names)
    if not models:
        return {"public": [], "personal": []}
    base = await _ontologies_for_models(models)
    public = []
    async for ontology in base.filter(user_id__isnull=True):
        public.append(await serialize_ontology(ontology, with_elements_count=True))
    personal = []
    if user_id is not None:
        async for ontology in base.filter(user_id=user_id):
            personal.append(await serialize_ontology(ontology, with_elements_count=True))
    return {"public": public, "personal": personal}


async def _get_ontology_or_404(ontology_id) -> Ontology:
    try:
        looked_up_id = uuid.UUID(str(ontology_id))
    except (ValueError, AttributeError, TypeError) as exc:
        raise NotFound("Онтология не найдена") from exc
    ontology = await Ontology.objects.filter(pk=looked_up_id).afirst()
    if ontology is None:
        raise NotFound("Онтология не найдена")
    return ontology


def _check_read_access(ontology: Ontology, user_id: int | None) -> None:
    if ontology.user_id is not None and ontology.user_id != user_id:
        raise NotFound("Онтология не найдена")


def _check_write_access(ontology: Ontology, user_id: int | None) -> None:
    if ontology.user_id is None:
        return
    if user_id is None:
        raise NotAuthenticated("Требуется авторизация")
    _check_read_access(ontology, user_id)


async def create_ontology(data: dict, user_id: int | None) -> dict:
    is_public = data.get("is_public")
    if is_public is None:
        is_public = user_id is None
    if not is_public and user_id is None:
        raise NotAuthenticated("Требуется авторизация")

    model_id = _parse_uuid(data.get("ontology_model_id"), field="ontology_model_id")
    ontology_model = await OntologyModel.objects.filter(pk=model_id).afirst()
    if ontology_model is None:
        raise ValidationError({"ontology_model_id": "Модель онтологии не найдена"})
    errors = await get_model_compatibility_errors(ontology_model)
    if errors:
        raise ValidationError(
            {
                "ontology_model_id": (
                    f"Модель онтологии несовместима: {ontology_model.name}: {'; '.join(errors)}"
                )
            }
        )

    name = data.get("name")
    if not name:
        raise ValidationError({"name": "Обязательное поле"})
    if await Ontology.objects.filter(name=name).aexists():
        raise ValidationError({"name": "Онтология с таким именем уже существует"})

    ontology = None
    try:
        ontology = await Ontology.objects.acreate(
            name=name,
            label=data.get("label"),
            description=data.get("description"),
            user_id=None if is_public else user_id,
        )
        await ontology.imports.aadd(ontology_model)
    except IntegrityError as exc:
        if ontology is not None:
            await ontology.adelete()
        raise ValidationError({"name": "Онтология с таким именем уже существует"}) from exc

    return await serialize_ontology(ontology, ontology_model_id=ontology_model.id)


async def get_ontology_detail(ontology_id: str, user_id: int | None) -> dict:
    ontology = await _get_ontology_or_404(ontology_id)
    _check_read_access(ontology, user_id)
    return await serialize_ontology(ontology)


async def delete_ontology(ontology_id: str, user_id: int | None) -> None:
    ontology = await _get_ontology_or_404(ontology_id)
    _check_write_access(ontology, user_id)
    await ontology.adelete()


async def _get_course_model(ontology: Ontology) -> OntologyModel:
    ontology_model = await find_course_model_for_ontology(ontology)
    if ontology_model is None:
        raise Conflict("Для онтологии не найдена совместимая модель")
    return ontology_model


async def _course_types(
    ontology_model: OntologyModel,
) -> tuple[dict[CourseElementType, VertexType], RelationshipType, dict]:
    settings = await get_effective_settings(ontology_model.name)
    type_names_by_code = {
        code: settings[VERTEX_ROLE_SETTINGS_KEYS[code]] for code in CourseElementType
    }
    types_by_code = {}
    for code, type_name in type_names_by_code.items():
        vertex_type = await find_vertex_type_in_family(
            ontology_model.id, type_name
        )
        if vertex_type is None:
            raise Conflict(
                "В модели онтологии или её импортах отсутствует тип вершины: "
                f"{type_name}"
            )
        types_by_code[code] = vertex_type

    hierarchy_type = await find_relationship_type_in_family(
        ontology_model.id, settings["hierarchy_relationship_type_name"]
    )
    if hierarchy_type is None:
        raise Conflict(
            "В модели онтологии или её импортах отсутствует тип иерархической связи"
        )
    return types_by_code, hierarchy_type, settings


def _parse_element_type(value) -> CourseElementType:
    try:
        return CourseElementType(str(value))
    except ValueError as exc:
        raise ValidationError({"type": "Недопустимый тип элемента"}) from exc


async def _get_element_or_404(ontology: Ontology, element_id, ontology_model: OntologyModel) -> Vertex:
    try:
        looked_up_id = uuid.UUID(str(element_id))
    except (ValueError, AttributeError, TypeError) as exc:
        raise NotFound("Элемент не найден") from exc
    settings = await get_effective_settings(ontology_model.name)
    type_ids = await _resolve_tree_type_ids(ontology_model, settings)
    element = (
        await Vertex.objects.filter(
            ontology=ontology,
            pk=looked_up_id,
            type_id__in=type_ids,
        )
        .select_related("type", "type__ontology_model", "ontology")
        .afirst()
    )
    if element is None:
        raise NotFound("Элемент не найден")
    return element


def _node_dict_from_vertex(vertex: Vertex, *, type_code: CourseElementType, parent_id=None, warning=None) -> dict:
    return {
        "id": str(vertex.id),
        "name": vertex.name,
        "label": vertex.label,
        "description": vertex.description,
        "type": type_code.value,
        "type_label": TYPE_LABEL[type_code],
        "parent_id": parent_id,
        "warning": warning,
    }


async def _parent_vertex(ontology: Ontology, element: Vertex, hierarchy_type: RelationshipType) -> Vertex | None:
    relationship = (
        await Relationship.objects.filter(ontology=ontology, type=hierarchy_type, target=element)
        .select_related("source__type")
        .order_by("id")
        .afirst()
    )
    if relationship is None:
        return None
    return relationship.source


async def _descendant_ids(ontology: Ontology, element: Vertex, hierarchy_type: RelationshipType) -> set:
    visited = {element.pk}
    frontier = [element.pk]
    while frontier:
        target_ids = {
            target_id
            async for target_id in Relationship.objects.filter(
                ontology=ontology, type=hierarchy_type, source_id__in=frontier
            ).values_list("target_id", flat=True)
        }
        next_frontier = [target_id for target_id in target_ids if target_id not in visited]
        visited.update(next_frontier)
        frontier = next_frontier
    return visited


def _vertex_sort_key(vertex: Vertex) -> tuple:
    return ((vertex.label or vertex.name or "").lower(), vertex.name or "", str(vertex.id))


async def _build_course_tree(ontology: Ontology, ontology_model: OntologyModel) -> list[dict]:
    types_by_code, hierarchy_type, settings = await _course_types(ontology_model)
    type_id_to_code = _type_code_by_type_id(types_by_code)
    vertices = [
        vertex
        async for vertex in Vertex.objects.filter(
            ontology=ontology, type_id__in=set(type_id_to_code)
        ).select_related("type")
    ]
    vertices_by_id = {vertex.pk: vertex for vertex in vertices}
    parents_by_child = {vertex_id: [] for vertex_id in vertices_by_id}
    relationships = [
        pair
        async for pair in Relationship.objects.filter(
            ontology=ontology,
            type=hierarchy_type,
            source_id__in=vertices_by_id.keys(),
            target_id__in=vertices_by_id.keys(),
        ).values_list("source_id", "target_id")
    ]
    for source_id, target_id in relationships:
        parents_by_child[target_id].append(source_id)

    chosen_parent: dict = {}
    structural_warnings: dict = {}
    for vertex_id, parent_ids in parents_by_child.items():
        unique_parent_ids = sorted(set(parent_ids), key=lambda pid: _vertex_sort_key(vertices_by_id[pid]))
        if len(unique_parent_ids) > 1:
            structural_warnings[vertex_id] = "У элемента несколько родителей; показан первый"
        if unique_parent_ids:
            chosen_parent[vertex_id] = unique_parent_ids[0]

    children_by_parent = {vertex_id: [] for vertex_id in vertices_by_id}
    for child_id, parent_id in chosen_parent.items():
        children_by_parent[parent_id].append(child_id)

    visited: set = set()

    def build(vertex_id, parent_id, override_warning=None):
        visited.add(vertex_id)
        vertex = vertices_by_id[vertex_id]
        if override_warning is not None:
            warning = override_warning
        elif vertex_id in structural_warnings:
            warning = structural_warnings[vertex_id]
        else:
            child_type = type_id_to_code[vertex.type_id]
            parent_type = (
                type_id_to_code[vertices_by_id[parent_id].type_id]
                if parent_id is not None
                else None
            )
            warning = hierarchy_warning(parent_type, child_type)
        node = _node_dict_from_vertex(
            vertex,
            type_code=type_id_to_code[vertex.type_id],
            parent_id=str(parent_id) if parent_id is not None else None,
            warning=warning,
        )
        node["children"] = []
        child_ids = sorted(
            (child_id for child_id in children_by_parent[vertex_id] if child_id not in visited),
            key=lambda child_id: _vertex_sort_key(vertices_by_id[child_id]),
        )
        for child_id in child_ids:
            node["children"].append(build(child_id, vertex_id))
        return node

    root_ids = sorted(
        (vertex_id for vertex_id in vertices_by_id if vertex_id not in chosen_parent),
        key=lambda vertex_id: _vertex_sort_key(vertices_by_id[vertex_id]),
    )
    roots = [build(vertex_id, None) for vertex_id in root_ids if vertex_id not in visited]
    for vertex_id in sorted(vertices_by_id, key=lambda vid: _vertex_sort_key(vertices_by_id[vid])):
        if vertex_id not in visited:
            roots.append(build(vertex_id, None, override_warning="Обнаружен цикл в иерархии"))
    roots.sort(key=lambda node: (node["label"] or node["name"] or "").lower())
    return roots


async def get_ontology_tree(ontology_id: str, user_id: int | None) -> dict:
    ontology = await _get_ontology_or_404(ontology_id)
    _check_read_access(ontology, user_id)
    ontology_model = await _get_course_model(ontology)
    return {
        "ontology": {
            "id": str(ontology.id),
            "name": ontology.name,
            "label": ontology.label,
            "description": ontology.description,
            "user_id": ontology.user_id,
        },
        "tree": await _build_course_tree(ontology, ontology_model),
    }


async def get_ontology_elements(ontology_id: str, user_id: int | None) -> list[dict]:
    tree_data = await get_ontology_tree(ontology_id, user_id)
    result: list[dict] = []

    def walk(nodes):
        for node in nodes:
            item = {key: value for key, value in node.items() if key != "children"}
            result.append(item)
            walk(node.get("children", []))

    walk(tree_data["tree"])
    return result


async def create_element(ontology_id: str, data: dict, user_id: int | None) -> dict:
    ontology = await _get_ontology_or_404(ontology_id)
    _check_write_access(ontology, user_id)
    ontology_model = await _get_course_model(ontology)
    types_by_code, hierarchy_type, settings = await _course_types(ontology_model)

    data = data or {}
    type_code = _parse_element_type(data.get("type"))
    name = data.get("name") or f"{type_code.value}_{uuid.uuid4().hex[:8]}"
    label = data.get("label") if data.get("label") not in (None, "") else name
    description = data.get("description")

    if await Vertex.objects.filter(ontology=ontology, name=name).aexists():
        raise ValidationError({"name": "Элемент с таким именем уже существует в онтологии"})

    parent = None
    parent_id = data.get("parent_id")
    if parent_id is not None:
        parent = await _get_element_or_404(ontology, parent_id, ontology_model)

    vertex = None
    try:
        vertex = await Vertex.objects.acreate(
            ontology=ontology,
            type=types_by_code[type_code],
            name=name,
            label=label,
            description=description,
        )
        if parent is not None:
            await Relationship.objects.acreate(
                name=f"hierarchy_{uuid.uuid4().hex}",
                ontology=ontology,
                type=hierarchy_type,
                source=parent,
                target=vertex,
            )
    except IntegrityError as exc:
        if vertex is not None:
            await vertex.adelete()
        raise ValidationError({"name": "Элемент с таким именем уже существует в онтологии"}) from exc
    except Exception:
        if vertex is not None:
            await vertex.adelete()
        raise

    parent_type = (
        _type_code_for_name(settings, parent.type.name) if parent is not None else None
    )
    warning = hierarchy_warning(parent_type, type_code)
    return _node_dict_from_vertex(
        vertex,
        type_code=type_code,
        parent_id=str(parent.pk) if parent is not None else None,
        warning=warning,
    )


async def update_element(ontology_id: str, element_id: str, data: dict, user_id: int | None) -> dict:
    ontology = await _get_ontology_or_404(ontology_id)
    _check_write_access(ontology, user_id)
    ontology_model = await _get_course_model(ontology)
    types_by_code, hierarchy_type, settings = await _course_types(ontology_model)
    type_id_to_code = _type_code_by_type_id(types_by_code)
    element = await _get_element_or_404(ontology, element_id, ontology_model)

    data = data or {}
    update_fields = []
    current_type_code = type_id_to_code.get(element.type_id)
    if current_type_code is None:
        raise Conflict(f"Тип вершины {element.type.name} не настроен как элемент курса")
    if "type" in data:
        type_code = _parse_element_type(data["type"])
        element.type = types_by_code[type_code]
        current_type_code = type_code
        update_fields.append("type")
    if "name" in data:
        name = data["name"]
        if not name:
            raise ValidationError({"name": "Обязательное поле"})
        if await Vertex.objects.filter(ontology=ontology, name=name).exclude(pk=element.pk).aexists():
            raise ValidationError({"name": "Элемент с таким именем уже существует в онтологии"})
        element.name = name
        update_fields.append("name")
    if "label" in data:
        element.label = data["label"]
        update_fields.append("label")
    if "description" in data:
        element.description = data["description"]
        update_fields.append("description")

    try:
        if update_fields:
            await element.asave(update_fields=update_fields)
    except IntegrityError as exc:
        raise ValidationError({"name": "Элемент с таким именем уже существует в онтологии"}) from exc

    parent = await _parent_vertex(ontology, element, hierarchy_type)
    parent_type = (
        type_id_to_code.get(parent.type_id) if parent is not None else None
    )
    warning = hierarchy_warning(parent_type, current_type_code)
    return _node_dict_from_vertex(
        element,
        type_code=current_type_code,
        parent_id=str(parent.pk) if parent is not None else None,
        warning=warning,
    )


async def delete_element(ontology_id: str, element_id: str, user_id: int | None) -> None:
    ontology = await _get_ontology_or_404(ontology_id)
    _check_write_access(ontology, user_id)
    ontology_model = await _get_course_model(ontology)
    _, hierarchy_type, _ = await _course_types(ontology_model)
    element = await _get_element_or_404(ontology, element_id, ontology_model)
    element_ids = await _descendant_ids(ontology, element, hierarchy_type)
    await Vertex.objects.filter(pk__in=element_ids).adelete()


async def move_element(ontology_id: str, element_id: str, parent_id: str | None, user_id: int | None) -> dict:
    ontology = await _get_ontology_or_404(ontology_id)
    _check_write_access(ontology, user_id)
    ontology_model = await _get_course_model(ontology)
    types_by_code, hierarchy_type, settings = await _course_types(ontology_model)
    type_id_to_code = _type_code_by_type_id(types_by_code)
    element = await _get_element_or_404(ontology, element_id, ontology_model)

    parent = None
    if parent_id is not None:
        parent = await _get_element_or_404(ontology, parent_id, ontology_model)
        if parent.pk == element.pk:
            raise ValidationError({"parent_id": "Нельзя переместить элемент в самого себя"})
        descendants = await _descendant_ids(ontology, element, hierarchy_type)
        if parent.pk in descendants:
            raise ValidationError({"parent_id": "Нельзя переместить элемент в собственного потомка"})

    if parent is not None:
        new_relationship = await Relationship.objects.acreate(
            name=f"hierarchy_{uuid.uuid4().hex}",
            ontology=ontology,
            type=hierarchy_type,
            source=parent,
            target=element,
        )
        await Relationship.objects.filter(
            ontology=ontology, type=hierarchy_type, target=element
        ).exclude(pk=new_relationship.pk).adelete()
    else:
        await Relationship.objects.filter(
            ontology=ontology, type=hierarchy_type, target=element
        ).adelete()

    element_type = type_id_to_code.get(element.type_id)
    if element_type is None:
        raise Conflict(f"Тип вершины {element.type.name} не настроен как элемент курса")
    parent_type = (
        type_id_to_code.get(parent.type_id) if parent is not None else None
    )
    warning = hierarchy_warning(parent_type, element_type)
    return _node_dict_from_vertex(
        element,
        type_code=element_type,
        parent_id=str(parent.pk) if parent is not None else None,
        warning=warning,
    )


async def get_element_instance(ontology_id, element_id, user_id: int | None) -> tuple[Ontology, OntologyModel, Vertex]:
    ontology = await _get_ontology_or_404(ontology_id)
    _check_read_access(ontology, user_id)
    ontology_model = await _get_course_model(ontology)
    element = await _get_element_or_404(ontology, element_id, ontology_model)
    return ontology, ontology_model, element


async def get_element_by_id(element_id):
    return await Vertex.objects.select_related("type", "type__ontology_model", "ontology").aget(pk=element_id)


async def serialize_element_for_api(
    ontology: Ontology, ontology_model: OntologyModel, element: Vertex
) -> dict:
    types_by_code, hierarchy_type, settings = await _course_types(ontology_model)
    type_id_to_code = _type_code_by_type_id(types_by_code)
    parent = await _parent_vertex(ontology, element, hierarchy_type)
    parent_type = (
        type_id_to_code.get(parent.type_id) if parent is not None else None
    )
    element_type = type_id_to_code.get(element.type_id)
    if element_type is None:
        raise Conflict(f"Тип вершины {element.type.name} не настроен как элемент курса")
    warning = hierarchy_warning(parent_type, element_type)
    return _node_dict_from_vertex(
        element,
        type_code=element_type,
        parent_id=str(parent.pk) if parent is not None else None,
        warning=warning,
    )


async def serialize_element_instance(element: Vertex) -> dict:
    ontology = await Ontology.objects.aget(pk=element.ontology_id)
    ontology_model = await _get_course_model(ontology)
    return await serialize_element_for_api(ontology, ontology_model, element)


async def _get_ontology_model_or_404(ontology_model_id) -> OntologyModel:
    try:
        looked_up_id = uuid.UUID(str(ontology_model_id))
    except (ValueError, AttributeError, TypeError) as exc:
        raise NotFound("Модель онтологии не найдена") from exc
    ontology_model = await OntologyModel.objects.filter(pk=looked_up_id).afirst()
    if ontology_model is None:
        raise NotFound("Модель онтологии не найдена")
    return ontology_model


async def get_model_vertex_type_names(ontology_model_id) -> list[str]:
    ontology_model = await _get_ontology_model_or_404(ontology_model_id)
    return await get_family_vertex_type_names(ontology_model.id)


async def get_model_relationship_type_names(ontology_model_id) -> list[str]:
    ontology_model = await _get_ontology_model_or_404(ontology_model_id)
    return await get_family_relationship_type_names(ontology_model.id)


async def get_model_type_property_names(ontology_model_id, type_name: str) -> list[str]:
    ontology_model = await _get_ontology_model_or_404(ontology_model_id)
    type_obj = await find_vertex_type_in_family(
        ontology_model.id, type_name
    )
    if type_obj is None:
        type_obj = await find_relationship_type_in_family(
            ontology_model.id, type_name
        )
    if type_obj is None:
        raise NotFound("Тип не найден")
    return sorted(await get_property_names_with_ancestors(type_obj))

