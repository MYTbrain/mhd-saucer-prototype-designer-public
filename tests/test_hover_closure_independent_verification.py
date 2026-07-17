import json
import subprocess
import sys


def test_independent_high_precision_fallback_passes_without_production_imports():
    result = subprocess.run(
        [sys.executable, "scripts/verify_hover_closure_math.py"],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["passed"] is True
    assert payload["production_modules_imported"] is False
    assert payload["working_precision_decimal_digits"] == 50
    assert all(section["passed"] for section in payload["sections"].values())
