# AT_ONTOLOGY_STRUCTURE

Компонент формирования иерархической структуры курса/дисциплины (F_s).

Типы вершин/связей, проверки совместимости и эндпоинты настроек учитывают
транзитивные импорты модели онтологии (семейство модели).

## Требования

- Python 3.12, Poetry
- RabbitMQ и запущенный `at_queue`
- `AT_USER_NG` (`AuthWorker`) для авторизации
- PostgreSQL для общей онтологической БД в production (SQLite для локальной разработки)

## Переменные окружения

Список и значения по умолчанию — в `.env.sample`. Основные группы:

- `DB_*` — служебная БД Django (`default`);
- `ONTOLOGY_DB_*` — общая онтологическая БД (`ontology`);
- `AT_ONTOLOGY_STRUCTURE_HOST`, `AT_ONTOLOGY_STRUCTURE_PORT` — адрес сервера;
- `RABBITMQ_*` — подключение к RabbitMQ / `at_queue`;
- `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOW_ALL_ORIGINS`, `CORS_ALLOWED_ORIGINS`;
- `AT_ONTOLOGY_STRUCTURE_DEFAULT_MODELS` — имена моделей через запятую для фильтрации по умолчанию.

## Стандартные модели онтологий и запуск

Файлы стандартных моделей поставляются внутри пакета `at-ontology` (`at_ontology.model_definitions`): `normative-types.mdl.yaml` и `applied-course-discipline-types-v20_12_2026.mdl.yaml`. При старте `python -m at_ontology_structure` после миграций автоматически:

1. загружает отсутствующие стандартные модели в общую `ontology`-БД (`at_ontology.model_definitions.load_standard_models_if_missing()` — можно переиспользовать в любом компоненте, зависящем от `at-ontology`);
2. создаёт настройки совместимости по умолчанию для стандартной модели курса (`OntologyModelSettings` в `default`-БД);
3. создаёт суперпользователя Django по `DJANGO_SUPERUSER_*` (`createsuperuser --no-input`); если переменные не заданы — fallback-создаёт временного суперпользователя `admin` / `1=qpALzm` (если его нет).

Ручная загрузка модели (при необходимости) выполняется командой `load_ontology_model` из `AT-ONTOLOGY` с путём к YAML из установленного пакета `at_ontology.model_definitions`.

## Запуск и проверка

```bash
poetry install
cp .env.sample .env
poetry run python -m at_ontology_structure
poetry run python -m at_ontology_structure call_command <command> [args]   # Django management-команда без запуска сервера
poetry run python manage.py test
pre-commit run --all-files
poetry build
```

В многокомпонентном production миграции общей `ontology`-БД должны применяться контролируемо (однократно, например через `AT-ONTOLOGY` или шаг развёртывания), чтобы несколько сервисов не запускали миграции одновременно.

## API

Префикс `/api/`:

- `GET /api/ontology-models/` — все модели онтологий с полями `compatible` (предположительно совместима по наличию обязательных типов вершин/связей и свойств) и `errors`; `?compatible=true` — только совместимые;
- `GET/POST /api/ontologies/` — список онтологий (`public`/`personal` при токене) и создание; query-параметр `models` — список имён моделей онтологий через запятую (например `?models=model-a,model-b`), по которым фильтруются онтологии, импортирующие эти модели;
- `POST /api/ontologies/{id}/elements/` — создание элемента;
- `GET /api/ontologies/{id}/tree/` — дерево структуры курса;
- `PATCH/DELETE /api/ontologies/{id}/elements/{element_id}/` — изменение/удаление элемента;
- `POST /api/ontologies/{id}/elements/{element_id}/move/` — перенос элемента;
- `GET/POST/PATCH/DELETE /api/ontology-model-settings/` — настройки совместимости моделей онтологий: маппинг всех типов вершин/связей и обязательные свойства по ролям (чтение открыто, изменение только суперпользователем с валидным токеном); `GET /api/ontology-model-settings/defaults/` — значения по умолчанию;
- `GET /api/ontology-models/{id}/vertex-types/`, `GET /api/ontology-models/{id}/relationship-types/`, `GET /api/ontology-models/{id}/properties/?type_name=...` — варианты для селектов настроек из БД;
- `/api/schema/`, `/api/swagger/`, `/api/redoc/` — OpenAPI/Swagger/Redoc.

Авторизация: заголовок `Authorization: Token <token>`; токен проверяется через `AuthWorker.verify_token` / `me` (`AT_USER_NG`) по `at_queue`.

Правила доступа:
- открытые онтологии (`user_id IS NULL`) доступны для просмотра, создания/изменения/удаления элементов и удаления онтологии без токена;
- личные онтологии видны и редактируются только владельцем с валидным токеном;
- настройки моделей онтологий (`/api/ontology-model-settings/`) может изменять только суперпользователь (без токена — 401, не-суперпользователь — 403).
