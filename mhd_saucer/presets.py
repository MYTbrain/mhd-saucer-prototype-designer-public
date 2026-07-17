from pathlib import Path
from typing import Any
import yaml


PRESET_DIR = Path(__file__).resolve().parents[1] / "presets"


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or {}


def load_all_presets(preset_dir: Path = PRESET_DIR) -> dict[str, Any]:
    presets: dict[str, Any] = {}
    for path in sorted(preset_dir.glob("*.yaml")):
        presets[path.stem] = load_yaml(path)
    return presets


def triple_nominal(value: Any) -> Any:
    """Return nominal value from [conservative, nominal, optimistic] triples."""
    if isinstance(value, list) and len(value) == 3:
        return value[1]
    return value


def named_preset(
    family_data: dict[str, Any], family_key: str, preset_name: str
) -> dict[str, Any]:
    try:
        return family_data[family_key][preset_name]
    except KeyError as exc:
        raise KeyError(f"Preset {family_key}.{preset_name} not found") from exc
