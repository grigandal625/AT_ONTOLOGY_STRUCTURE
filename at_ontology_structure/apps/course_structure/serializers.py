from adrf import fields
from adrf import serializers

from at_ontology.apps.ontology.models import Ontology
from at_ontology.apps.ontology.models import Vertex
from at_ontology.apps.ontology_model.models import OntologyModel
from at_ontology_structure.apps.course_structure import service
from at_ontology_structure.apps.course_structure.compatibility import get_model_compatibility_errors
from at_ontology_structure.apps.course_structure.enums import CourseElementType
from at_ontology_structure.apps.course_structure.enums import DEFAULT_MODEL_SETTINGS
from at_ontology_structure.apps.course_structure.models import OntologyModelSettings

TYPE_CHOICES = [type_code.value for type_code in CourseElementType]


class UUIDField(fields.UUIDField):
    async def ato_internal_value(self, data):
        return self.to_internal_value(data)

    async def ato_representation(self, value):
        return self.to_representation(value)


class OntologyModelSerializer(serializers.ModelSerializer):
    id = UUIDField(read_only=True)
    compatible = fields.SerializerMethodField()
    errors = fields.SerializerMethodField()

    class Meta:
        model = OntologyModel
        fields = ("id", "name", "label", "description", "compatible", "errors")

    async def get_compatible(self, obj) -> bool:
        return not await get_model_compatibility_errors(obj)

    async def get_errors(self, obj) -> list[str]:
        return await get_model_compatibility_errors(obj)


class OntologySerializer(serializers.ModelSerializer):
    id = UUIDField(read_only=True)
    ontology_model_id = UUIDField(required=False, allow_null=True)
    is_public = fields.BooleanField(required=False, write_only=True)
    elements_count = fields.IntegerField(read_only=True)

    class Meta:
        model = Ontology
        fields = (
            "id",
            "name",
            "label",
            "description",
            "user_id",
            "ontology_model_id",
            "is_public",
            "elements_count",
        )
        read_only_fields = ("id", "user_id", "elements_count")

    async def ato_representation(self, instance):
        return await service.serialize_ontology_for_api(instance)

    async def acreate(self, validated_data):
        ontology_model_id = validated_data.pop("ontology_model_id", None)
        is_public = validated_data.pop("is_public", None)
        data = dict(validated_data)
        data["ontology_model_id"] = str(ontology_model_id) if ontology_model_id is not None else None
        if is_public is not None:
            data["is_public"] = is_public
        request = self.context.get("request")
        user = getattr(request, "user", None)
        user_id = int(user.pk) if user is not None and getattr(user, "is_authenticated", False) else None
        result = await service.create_ontology(data, user_id=user_id)
        return await Ontology.objects.aget(pk=result["id"])


class ElementSerializer(serializers.ModelSerializer):
    id = UUIDField(read_only=True)
    name = fields.CharField(max_length=255, required=False, allow_null=True, allow_blank=True)
    type = fields.CharField(max_length=255)
    type_label = fields.CharField(read_only=True)
    parent_id = UUIDField(required=False, allow_null=True, default=None)
    warning = fields.CharField(read_only=True, allow_null=True)

    class Meta:
        model = Vertex
        fields = ("id", "name", "label", "description", "type", "type_label", "parent_id", "warning")
        read_only_fields = ("id", "type_label", "warning")

    def get_user_id(self):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            return int(user.pk)
        return None

    async def ato_representation(self, instance):
        return await service.serialize_element_instance(instance)

    async def acreate(self, validated_data):
        type_code = validated_data.pop("type")
        parent_id = validated_data.pop("parent_id", None)
        data = dict(validated_data)
        data["type"] = type_code
        if parent_id is not None:
            data["parent_id"] = str(parent_id)
        result = await service.create_element(
            str(self.context.get("ontology_id")), data, user_id=self.get_user_id()
        )
        return await service.get_element_by_id(result["id"])

    async def aupdate(self, instance, validated_data):
        type_code = validated_data.pop("type", None)
        validated_data.pop("parent_id", None)
        data = dict(validated_data)
        if type_code is not None:
            data["type"] = type_code
        result = await service.update_element(
            str(self.context.get("ontology_id")), str(instance.pk), data, user_id=self.get_user_id()
        )
        return await service.get_element_by_id(result["id"])


class MoveElementSerializer(serializers.ModelSerializer):
    parent_id = UUIDField(required=True, allow_null=True)

    class Meta:
        model = Vertex
        fields = ("parent_id",)


class OntologyModelSettingsSerializer(serializers.ModelSerializer):
    id = UUIDField(read_only=True)

    class Meta:
        model = OntologyModelSettings
        fields = ("id", "ontology_model_name", *DEFAULT_MODEL_SETTINGS.keys())
