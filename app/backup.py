"""Создание и проверка восстановления резервной копии контента."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .main import _abs, load_config
from .storage import Storage
from .validation import load_schema, validate_dataset


def create_backup(storage: Storage, destination: Path) -> Path:
    """Сохраняет согласованный снимок хранилища в JSON-файл."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    snapshot = storage.all()
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(destination)
    return destination


def restore_backup(storage: Storage, source: Path, schema: dict) -> int:
    """Проверяет весь файл резервной копии и атомарно восстанавливает контент."""
    source = Path(source)
    payload = json.loads(source.read_text(encoding="utf-8"))
    errors = validate_dataset(payload, schema)
    if errors:
        raise ValueError(f"Резервная копия не прошла проверку: {errors}")
    storage.replace_all(payload)
    return len(payload)


def main() -> None:
    parser = argparse.ArgumentParser(description="Резервное копирование Aksio JSON-хранилища")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--backup", type=Path, help="путь для создания резервной копии")
    group.add_argument("--restore", type=Path, help="путь к резервной копии для восстановления")
    args = parser.parse_args()

    cfg = load_config()
    storage = Storage(_abs(cfg["app"]["data_path"]), _abs(cfg["app"]["seed_path"]))
    if args.backup:
        print(f"Резервная копия создана: {create_backup(storage, args.backup)}")
        return
    schema = load_schema(_abs(cfg["app"]["schema_path"]))
    count = restore_backup(storage, args.restore, schema)
    print(f"Восстановлено записей: {count}")


if __name__ == "__main__":
    main()
