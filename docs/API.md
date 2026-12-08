# HTTP API Aksio

## Публичные маршруты

- `GET /api/items` — список опубликованных материалов; параметры `q`, `kind`, `topic`, `page`, `page_size`.
- `GET /api/search` — тот же контракт поиска и фильтров.
- `GET /api/items/{slug}` — публичная проекция карточки.
- `GET /` — главная страница со списком.
- `GET /materials`, `/news`, `/events` — списки по виду.
- `GET /about`, `/directions`, `/contacts` — статические разделы из `data/pages/*.json`.

`page_size` находится в диапазоне 1–50. Публичны только записи `published`, у которых `published_at` не позже текущего времени. Черновик, архив и неизвестный slug дают 404.

## Редакторские маршруты

Все маршруты ниже, кроме входа, требуют действующей сессии редактора. Для изменяющих запросов интерфейс автоматически передаёт `X-CSRF-Token`.

- `POST /editor/login` — form-поле `token`; выдаёт подписанную сессию и CSRF-cookie.
- `POST /editor/logout` — завершает сессию; требует CSRF-токен.
- `GET /editor/api/items` — список для редактора.
- `POST /editor/api/items` — создание; сервер задаёт `draft`, `version=1`, `published_at=null`, `created_at` и `updated_at`.
- `PUT /editor/api/items/{id}` — частичное редактирование; тело содержит `expected_version` и изменяемые поля. Серверные поля `id`, `created_at`, `updated_at`, `version`, `status`, `published_at` нельзя менять через этот маршрут.
- `POST /editor/api/items/{id}/publish` — тело `{"expected_version": n}`.
- `POST /editor/api/items/{id}/archive` — тело `{"expected_version": n}`.
- `POST /editor/api/items/{id}/restore` — тело `{"expected_version": n}`.
- `POST /editor/api/import` — полный JSON-массив, атомарно заменяющий весь набор контента.

## Ошибки

- `400` — некорректные параметры, отсутствующий или неверный `expected_version`, попытка изменить серверное поле.
- `401` — нет действующей сессии.
- `403` — CSRF-токен отсутствует или неверен.
- `404` — публичная запись отсутствует или закрыта; редакторская запись не найдена.
- `409` — устаревшая версия или недопустимый переход статуса.
- `422` — данные не прошли валидацию; ответ содержит диагностику.

При неуспешной операции содержимое хранилища не меняется.
