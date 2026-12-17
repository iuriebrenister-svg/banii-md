import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

DATA_FILE = Path("data.json")


def load_existing() -> dict:
    if not DATA_FILE.exists():
        return {}
    try:
        content = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        return content if isinstance(content, dict) else {}
    except json.JSONDecodeError:
        return {}


def safe_merge_and_save(new_sections: dict) -> dict:
    current = load_existing()
    for section, value in new_sections.items():
        if value in (None, "", [], {}):
            continue
        current[section] = value
    current["updated_at"] = datetime.now(timezone.utc).isoformat()

    with NamedTemporaryFile("w", encoding="utf-8", dir=DATA_FILE.parent, delete=False) as tmp:
        json.dump(current, tmp, ensure_ascii=False, indent=2)
        tmp_path = Path(tmp.name)

    tmp_path.replace(DATA_FILE)
    return current
