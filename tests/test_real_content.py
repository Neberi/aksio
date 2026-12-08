import json
from pathlib import Path

from app.validation import load_schema, validate_dataset

ROOT = Path(__file__).parent.parent


def test_real_content_is_separate_and_contract_valid():
    seed = json.loads((ROOT / "data" / "content_seed.json").read_text(encoding="utf-8"))
    real = json.loads((ROOT / "data" / "real_content.json").read_text(encoding="utf-8"))
    schema = load_schema(ROOT / "data" / "content_schema.json")
    assert len(real) >= 3
    assert not ({item["id"] for item in seed} & {item["id"] for item in real})
    assert all(item["status"] == "draft" for item in real)
    assert all(item["source_url"].startswith("https://") for item in real)
    assert validate_dataset(real, schema) == []
