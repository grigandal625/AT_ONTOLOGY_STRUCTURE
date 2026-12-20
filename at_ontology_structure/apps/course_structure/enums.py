from enum import StrEnum


class CourseElementType(StrEnum):
    SECTION = "section"
    SUBSECTION = "subsection"
    TOPIC = "topic"
    SUBTOPIC = "subtopic"


DEFAULT_COURSE_ELEMENT_TYPE_NAME = "CourceDiscipline.vertex_types.CourseElement"
DEFAULT_SECTION_TYPE_NAME = "CourceDiscipline.vertex_types.Section"
DEFAULT_SUBSECTION_TYPE_NAME = "CourceDiscipline.vertex_types.Subsection"
DEFAULT_TOPIC_TYPE_NAME = "CourceDiscipline.vertex_types.Topic"
DEFAULT_SUBTOPIC_TYPE_NAME = "CourceDiscipline.vertex_types.Subtopic"
DEFAULT_COMPETENCE_TYPE_NAME = "CourceDiscipline.vertex_types.Competence"

DEFAULT_VERTEX_TYPE_NAMES = {
    CourseElementType.SECTION: DEFAULT_SECTION_TYPE_NAME,
    CourseElementType.SUBSECTION: DEFAULT_SUBSECTION_TYPE_NAME,
    CourseElementType.TOPIC: DEFAULT_TOPIC_TYPE_NAME,
    CourseElementType.SUBTOPIC: DEFAULT_SUBTOPIC_TYPE_NAME,
}

DEFAULT_HIERARCHY_RELATIONSHIP_TYPE_NAME = "CourceDiscipline.relationship_types.Hierarchy"
DEFAULT_AGREGATION_RELATIONSHIP_TYPE_NAME = "CourceDiscipline.relationship_types.Agregation"
DEFAULT_ASSOCIATION_RELATIONSHIP_TYPE_NAME = "CourceDiscipline.relationship_types.Association"
DEFAULT_WEAK_RELATIONSHIP_TYPE_NAME = "CourceDiscipline.relationship_types.Weak"
DEFAULT_COMPETENCE_HIERARCHY_RELATIONSHIP_TYPE_NAME = (
    "CourceDiscipline.relationship_types.CompetenceHierarchy"
)
DEFAULT_COMPETENCE_TO_ELEMENT_RELATIONSHIP_TYPE_NAME = (
    "CourceDiscipline.relationship_types.CompetenceToElement"
)

DEFAULT_SECTION_QUESTION_FIELD_NAME = "questions"
DEFAULT_SUBSECTION_QUESTION_FIELD_NAME = "questions"
DEFAULT_TOPIC_QUESTION_FIELD_NAME = "questions"
DEFAULT_SUBTOPIC_QUESTION_FIELD_NAME = "questions"
DEFAULT_COMPETENCE_CODE_FIELD_NAME = "code"
DEFAULT_COMPETENCE_DESCRIPTION_FIELD_NAME = "description"
DEFAULT_COMPETENCE_TO_ELEMENT_WEIGHT_FIELD_NAME = "weight"

DEFAULT_MODEL_SETTINGS = {
    "course_element_type_name": DEFAULT_COURSE_ELEMENT_TYPE_NAME,
    "section_type_name": DEFAULT_SECTION_TYPE_NAME,
    "subsection_type_name": DEFAULT_SUBSECTION_TYPE_NAME,
    "topic_type_name": DEFAULT_TOPIC_TYPE_NAME,
    "subtopic_type_name": DEFAULT_SUBTOPIC_TYPE_NAME,
    "competence_type_name": DEFAULT_COMPETENCE_TYPE_NAME,
    "hierarchy_relationship_type_name": DEFAULT_HIERARCHY_RELATIONSHIP_TYPE_NAME,
    "agregation_relationship_type_name": DEFAULT_AGREGATION_RELATIONSHIP_TYPE_NAME,
    "association_relationship_type_name": DEFAULT_ASSOCIATION_RELATIONSHIP_TYPE_NAME,
    "weak_relationship_type_name": DEFAULT_WEAK_RELATIONSHIP_TYPE_NAME,
    "competence_hierarchy_relationship_type_name": DEFAULT_COMPETENCE_HIERARCHY_RELATIONSHIP_TYPE_NAME,
    "competence_to_element_relationship_type_name": DEFAULT_COMPETENCE_TO_ELEMENT_RELATIONSHIP_TYPE_NAME,
    "section_question_field_name": DEFAULT_SECTION_QUESTION_FIELD_NAME,
    "subsection_question_field_name": DEFAULT_SUBSECTION_QUESTION_FIELD_NAME,
    "topic_question_field_name": DEFAULT_TOPIC_QUESTION_FIELD_NAME,
    "subtopic_question_field_name": DEFAULT_SUBTOPIC_QUESTION_FIELD_NAME,
    "competence_code_field_name": DEFAULT_COMPETENCE_CODE_FIELD_NAME,
    "competence_description_field_name": DEFAULT_COMPETENCE_DESCRIPTION_FIELD_NAME,
    "competence_to_element_weight_field_name": DEFAULT_COMPETENCE_TO_ELEMENT_WEIGHT_FIELD_NAME,
}

VERTEX_ROLE_SETTINGS_KEYS = {
    CourseElementType.SECTION: "section_type_name",
    CourseElementType.SUBSECTION: "subsection_type_name",
    CourseElementType.TOPIC: "topic_type_name",
    CourseElementType.SUBTOPIC: "subtopic_type_name",
}
VERTEX_ROLE_QUESTION_FIELD_KEYS = {
    CourseElementType.SECTION: "section_question_field_name",
    CourseElementType.SUBSECTION: "subsection_question_field_name",
    CourseElementType.TOPIC: "topic_question_field_name",
    CourseElementType.SUBTOPIC: "subtopic_question_field_name",
}

TYPE_TO_VERTEX_NAME = {code: DEFAULT_VERTEX_TYPE_NAMES[code] for code in CourseElementType}
VERTEX_NAME_TO_TYPE = {name: code for code, name in TYPE_TO_VERTEX_NAME.items()}

TYPE_LABEL = {
    CourseElementType.SECTION: "Раздел",
    CourseElementType.SUBSECTION: "Подраздел",
    CourseElementType.TOPIC: "Тема",
    CourseElementType.SUBTOPIC: "Подтема",
}

HIERARCHY_RELATIONSHIP_NAME = DEFAULT_HIERARCHY_RELATIONSHIP_TYPE_NAME

RECOMMENDED_CHILD = {
    None: CourseElementType.SECTION,
    CourseElementType.SECTION: CourseElementType.SUBSECTION,
    CourseElementType.SUBSECTION: CourseElementType.TOPIC,
    CourseElementType.TOPIC: CourseElementType.SUBTOPIC,
    CourseElementType.SUBTOPIC: CourseElementType.SUBTOPIC,
}


def hierarchy_warning(parent_type: CourseElementType | None, child_type: CourseElementType) -> str | None:
    expected_child = RECOMMENDED_CHILD[parent_type]
    if child_type == expected_child:
        return None
    if parent_type is None:
        return (
            f"Рекомендуется размещать в корне элемент типа «{TYPE_LABEL[expected_child]}», "
            f"а не «{TYPE_LABEL[child_type]}»"
        )
    return (
        f"Для «{TYPE_LABEL[parent_type]}» рекомендуется дочерний тип «{TYPE_LABEL[expected_child]}», "
        f"а не «{TYPE_LABEL[child_type]}»"
    )
