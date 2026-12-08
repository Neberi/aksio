# Aksio

Небольшой веб-сервис для публикаций, новостей и мероприятий. Проект запускается локально на Windows через PowerShell.

## Запуск на Windows (PowerShell)

Все команды выполняйте из корневой папки проекта `aksio` — там, где находятся `requirements.txt`, `config.example.toml` и папка `app`.

### 1. Проверить Python

```powershell
py --version
```

Рекомендуется Python 3.11 или новее. Проверенный вариант запуска: Python 3.14.5.

### 2. Создать и активировать виртуальное окружение

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

После активации в начале строки терминала появится `(.venv)`.

Если PowerShell блокирует запуск `Activate.ps1`, выполните в этом же окне (это действует только для текущего процесса PowerShell), а затем повторите активацию:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 3. Установить зависимости

```powershell
python -m pip install -r requirements.txt
```

Предупреждения pip вида `Cache entry deserialization failed, entry ignored` сами по себе не означают ошибку установки. Если в конце есть `Successfully installed ...`, установка завершилась.

### 4. Создать конфигурацию

```powershell
Copy-Item config.example.toml config.toml
```

Откройте `config.toml` в редакторе и замените значения в секции `[auth]`:

```toml
[auth]
editor_token = "ВСТАВЬТЕ_СЛУЧАЙНЫЙ_ТОКЕН"
secret_key = "ВСТАВЬТЕ_СЛУЧАЙНЫЙ_СЕКРЕТ"
session_max_age = 3600
cookie_secure = false
```

Сгенерируйте новые случайные значения командами ниже. Скопируйте первый результат в `editor_token`, второй — в `secret_key`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Требования: `editor_token` — не короче 24 символов, `secret_key` — не короче 32 символов. Не публикуйте эти значения и не отправляйте их в переписках. Если секреты уже попадали в сообщения или публичные файлы, сгенерируйте новые и замените их в `config.toml`.

### 5. Запустить сайт

```powershell
uvicorn app.main:create_app --factory --reload
```

Когда сервер запустится, откройте в браузере:

- Главная страница: http://127.0.0.1:8000/
- Вход в редактор: http://127.0.0.1:8000/editor/login

Для входа в редактор используйте значение `editor_token` из `config.toml`.

Остановить сервер можно сочетанием `Ctrl+C` в окне PowerShell, где запущен Uvicorn.

## Запуск тестов

При активированном виртуальном окружении выполните в корневой папке проекта:

```powershell
python -m pytest -v
```

Если сервер запущен в этом же окне, сначала остановите его через `Ctrl+C`. Либо откройте второе окно PowerShell, перейдите в папку проекта и активируйте `.venv`.

## Важные замечания

- При последующих запусках не нужно повторно создавать `.venv` и устанавливать зависимости. Достаточно открыть PowerShell в папке проекта, выполнить `.\.venv\Scripts\Activate.ps1`, затем запустить Uvicorn.
- Файл `config.toml` содержит секреты и не должен публиковаться или передаваться другим людям.
- Рабочие данные хранятся отдельно от исходного набора. Перед ручным изменением или заменой файлов данных сделайте резервную копию.
- Не запускайте несколько worker-процессов с одним JSON-хранилищем: оно рассчитано на один процесс.


## Запуск на Linux/macOS

Все команды выполняйте из корневой папки проекта `aksio` — там, где находятся `requirements.txt`, `config.example.toml` и папка `app`.

### 1. Проверить Python

```bash
python3 --version
```

Рекомендуется Python 3.11 или новее.

### 2. Создать и активировать виртуальное окружение

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Установить зависимости

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Создать локальную конфигурацию

```bash
cp config.example.toml config.toml
python -c "import secrets; print(secrets.token_urlsafe(32))"
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Вставьте два сгенерированных значения в `editor_token` и `secret_key` секции `[auth]` файла `config.toml`. Не публикуйте этот файл: он содержит локальные секреты.

### 5. Запустить сайт

```bash
uvicorn app.main:create_app --factory --reload
```

Откройте `http://127.0.0.1:8000/`. Для редактора используйте `http://127.0.0.1:8000/editor/login`. Остановка сервера — `Ctrl+C`.

### 6. Запустить тесты

```bash
python -m pytest -v
```

## Состав безопасного выпуска

В архив передачи включайте исходный код, тесты, документацию, демонстрационные данные, `config.example.toml`, `VERSION` и `requirements.txt`. Не включайте `.venv`, `config.toml`, `data/runtime_store.json`, `.pytest_cache`, `.idea`, `__pycache__` и другие локальные или секретные файлы. После изменения состава выпуска пересчитайте SHA-256 ZIP.
