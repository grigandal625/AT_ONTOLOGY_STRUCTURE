import os

DEFAULT_SUPERUSER_USERNAME = "admin"
DEFAULT_SUPERUSER_PASSWORD = "1=qpALzm"
DEFAULT_SUPERUSER_EMAIL = "admin@example.com"


def preload_standard_models() -> list[str]:
    from at_ontology.model_definitions import load_standard_models_if_missing

    return load_standard_models_if_missing()


def ensure_default_superuser():
    from django.contrib.auth import get_user_model

    username = os.getenv("DJANGO_SUPERUSER_USERNAME", DEFAULT_SUPERUSER_USERNAME)
    email = os.getenv("DJANGO_SUPERUSER_EMAIL", DEFAULT_SUPERUSER_EMAIL)
    password = os.getenv("DJANGO_SUPERUSER_PASSWORD", DEFAULT_SUPERUSER_PASSWORD)
    User = get_user_model()
    user = User.objects.filter(username=username).first()
    if user is None:
        return User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
    update_fields = []
    if not user.is_staff:
        user.is_staff = True
        update_fields.append("is_staff")
    if not user.is_superuser:
        user.is_superuser = True
        update_fields.append("is_superuser")
    if not user.is_active:
        user.is_active = True
        update_fields.append("is_active")
    if email and user.email != email:
        user.email = email
        update_fields.append("email")
    if password and not user.check_password(password):
        user.set_password(password)
        update_fields.append("password")
    if update_fields:
        user.save(update_fields=update_fields)
    return user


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
