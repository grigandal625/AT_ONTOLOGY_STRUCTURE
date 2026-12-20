DEFAULT_SUPERUSER_USERNAME = "admin"
DEFAULT_SUPERUSER_PASSWORD = "1=qpALzm"
DEFAULT_SUPERUSER_EMAIL = "admin@example.com"


def preload_standard_models() -> list[str]:
    from at_ontology.model_definitions import load_standard_models_if_missing

    return load_standard_models_if_missing()


def ensure_default_superuser():
    from django.contrib.auth import get_user_model

    User = get_user_model()
    if not User.objects.filter(username=DEFAULT_SUPERUSER_USERNAME).exists():
        return User.objects.create_superuser(
            username=DEFAULT_SUPERUSER_USERNAME,
            email=DEFAULT_SUPERUSER_EMAIL,
            password=DEFAULT_SUPERUSER_PASSWORD,
        )
    return None


def ensure_default_model_settings():
    from at_ontology.model_definitions import get_standard_models

    from at_ontology_structure.apps.course_structure.enums import DEFAULT_MODEL_SETTINGS
    from at_ontology_structure.apps.course_structure.models import OntologyModelSettings

    created = []
    for model_name, _path in get_standard_models():
        if not model_name.startswith("applied-course-discipline-types"):
            continue
        settings, was_created = OntologyModelSettings.objects.get_or_create(
            ontology_model_name=model_name,
            defaults=dict(DEFAULT_MODEL_SETTINGS),
        )
        if was_created:
            created.append(settings.ontology_model_name)
    return created


def prepare_environment():
    loaded_models = preload_standard_models()
    created_settings = ensure_default_model_settings()
    ensure_default_superuser()
    return {"models": loaded_models, "settings": created_settings}
