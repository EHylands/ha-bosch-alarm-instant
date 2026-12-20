"""Generate translations/en.json from strings.json.

Home Assistant only resolves ``[%key:...]`` references in strings.json for
built-in integrations, so a custom integration has to ship them resolved.
Run with the test venv, which provides Home Assistant's common strings:

    .venv/bin/python script/translations.py
"""

import json
from pathlib import Path
import re
from typing import Any

import homeassistant

INTEGRATION = Path(__file__).parent.parent / "custom_components" / "bosch_alarm"
KEY_REFERENCE = re.compile(r"\[%key:([a-z0-9_]+(?:::[a-z0-9_-]+)+)%\]")


def lookup(sources: dict[str, Any], key: str) -> str:
    """Return the string a ``[%key:...]`` reference points to."""
    value: Any = sources
    for part in key.split("::"):
        value = value[part]
    if not isinstance(value, str):
        raise ValueError(f"Reference {key} does not point to a string")
    return resolve(sources, value)


def resolve(sources: dict[str, Any], value: Any) -> Any:
    """Replace every ``[%key:...]`` reference in value."""
    if isinstance(value, dict):
        return {key: resolve(sources, item) for key, item in value.items()}
    if isinstance(value, str):
        return KEY_REFERENCE.sub(lambda match: lookup(sources, match[1]), value)
    return value


def main() -> None:
    """Write translations/en.json."""
    strings = json.loads((INTEGRATION / "strings.json").read_text())
    common = json.loads(
        (Path(homeassistant.__file__).parent / "strings.json").read_text()
    )
    sources = common | {"component": {INTEGRATION.name: strings}}
    translations = INTEGRATION / "translations"
    translations.mkdir(exist_ok=True)
    (translations / "en.json").write_text(
        json.dumps(resolve(sources, strings), indent=2, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    main()
