import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _

from at_ontology_structure.apps.course_structure.enums import DEFAULT_MODEL_SETTINGS


def default_required_fields():
    """Legacy callable referenced by migration 0001."""
    return ["questions"]


class OntologyModelSettings(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, verbose_name=_("id"))
    ontology_model_name = models.CharField(max_length=255, unique=True, verbose_name=_("ontology_model_name"))

    course_element_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["course_element_type_name"],
        verbose_name=_("course_element_type_name"),
    )
    section_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["section_type_name"],
        verbose_name=_("section_type_name"),
    )
    subsection_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["subsection_type_name"],
        verbose_name=_("subsection_type_name"),
    )
    topic_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["topic_type_name"],
        verbose_name=_("topic_type_name"),
    )
    subtopic_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["subtopic_type_name"],
        verbose_name=_("subtopic_type_name"),
    )
    competence_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["competence_type_name"],
        verbose_name=_("competence_type_name"),
    )

    hierarchy_relationship_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["hierarchy_relationship_type_name"],
        verbose_name=_("hierarchy_relationship_type_name"),
    )
    agregation_relationship_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["agregation_relationship_type_name"],
        verbose_name=_("agregation_relationship_type_name"),
    )
    association_relationship_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["association_relationship_type_name"],
        verbose_name=_("association_relationship_type_name"),
    )
    weak_relationship_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["weak_relationship_type_name"],
        verbose_name=_("weak_relationship_type_name"),
    )
    competence_hierarchy_relationship_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["competence_hierarchy_relationship_type_name"],
        verbose_name=_("competence_hierarchy_relationship_type_name"),
    )
    competence_to_element_relationship_type_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["competence_to_element_relationship_type_name"],
        verbose_name=_("competence_to_element_relationship_type_name"),
    )

    section_question_field_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["section_question_field_name"],
        verbose_name=_("section_question_field_name"),
    )
    subsection_question_field_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["subsection_question_field_name"],
        verbose_name=_("subsection_question_field_name"),
    )
    topic_question_field_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["topic_question_field_name"],
        verbose_name=_("topic_question_field_name"),
    )
    subtopic_question_field_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["subtopic_question_field_name"],
        verbose_name=_("subtopic_question_field_name"),
    )
    competence_code_field_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["competence_code_field_name"],
        verbose_name=_("competence_code_field_name"),
    )
    competence_description_field_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["competence_description_field_name"],
        verbose_name=_("competence_description_field_name"),
    )
    competence_to_element_weight_field_name = models.CharField(
        max_length=255,
        default=DEFAULT_MODEL_SETTINGS["competence_to_element_weight_field_name"],
        verbose_name=_("competence_to_element_weight_field_name"),
    )

    class Meta:
        verbose_name = _("ontology_model_settings")
        verbose_name_plural = _("ontology_model_settings")
        ordering = ["ontology_model_name"]

    def __str__(self):
        return self.ontology_model_name
