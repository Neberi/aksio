# Рабочая матрица прослеживаемости требований

Матрица отражает текущее состояние исходного кода Aksio. Столбец «Подтверждение» ссылается на автоматические тесты или на ручной протокол; незаполненные ручные проверки не считаются пройденными.

| ID | Требование | Компонент | Проверка | Подтверждение / состояние |
|---|---|---|---|---|
| R-01 | Публично доступны только опубликованные записи с наступившей датой публикации | `routes/public.py` | `test_hidden_items_not_exposed`, `test_future_published_item_is_not_public` | Автотесты пройдены |
| R-02 | Поиск, фильтры, сортировка и пагинация соответствуют контракту | `search.py`, `listing.py` | `test_search_cases`, `test_filters`, `test_second_page`, `test_bad_parameters_return_400` | Автотесты пройдены |
| R-03 | Неавторизованные изменения запрещены | `auth.py`, `routes/editor.py` | `test_requires_auth`, `test_direct_mutations_require_authentication` | Автотесты пройдены |
| R-04 | Изменяющие запросы защищены CSRF-токеном | `auth.py`, шаблоны редактора | `test_mutating_request_requires_csrf_token` | Автотест пройден |
| R-05 | Создание формирует черновик версии 1 | `routes/editor.py` | `test_create_valid`, `test_create_cannot_publish_client_side` | Автотесты пройдены |
| R-06 | Обновление проверяет `expected_version` атомарно | `storage.py`, `routes/editor.py` | `test_update_stale_version_conflict` | Автотест пройден |
| R-07 | Переходы статусов сохраняют правила дат и версий | `routes/editor.py` | `test_publish_archive_restore_lifecycle` | Автотест пройден |
| R-08 | Импорт полностью и атомарно заменяет набор контента | `routes/editor.py`, `storage.py` | `tests/test_import.py` | Автотесты пройдены |
| R-09 | Дубликаты ID и slug отклоняются по всему набору | `validation.py`, `routes/editor.py` | `test_create_duplicate_slug`, `test_update_duplicate_slug_rejected_for_full_dataset` | Автотесты пройдены |
| R-10 | Публичная карточка не раскрывает внутренние поля | `models.py`, `routes/public.py` | `test_detail_api_hides_editor_fields` | Автотест пройден |
| R-11 | Статические разделы отделены от шаблонов | `data/pages/*.json`, `page.html` | `test_required_static_pages_are_available` | Автотесты пройдены; тексты требуют подтверждения |
| R-12 | Данные резервируются и восстанавливаются в новом состоянии | `app/backup.py` | `test_backup_restore_into_new_storage`, `test_invalid_backup_does_not_replace_storage` | Автотесты пройдены |
| R-13 | Две реализации поиска дают одинаковый результат независимому эталону | `search.py`, `search_sql.py` | `benchmarks/run_benchmark.py` | Все корпуса и запросы совпали |
| R-14 | Адаптивность и клавиатурная доступность проверены вручную | CSS и шаблоны | `accessibility_responsive_checklist.md` | Не проверено вручную |
| R-15 | Проведено пользовательское испытание двумя независимыми тестировщиками | Публичный сайт и редактор | `user_test_protocol_template.md` | Требуется провести |
| R-16 | Подготовлены не менее трёх реальных аннотаций | `real_annotations.json`, `real_content.json` | Проверка происхождения и валидация набора | Аннотации подготовлены из материалов архива; перед публикацией нужна проверка источников |
