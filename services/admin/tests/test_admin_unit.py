import pytest
from pydantic import ValidationError

from app.schemas import DepartmentIn
from app.settings_rules import DEFAULT_SETTINGS, validate_setting


def test_department_code_is_uppercased_and_validated():
    assert DepartmentIn(code="dsi", name="DSI").code == "DSI"
    with pytest.raises(ValidationError):
        DepartmentIn(code="d s i", name="DSI")
    with pytest.raises(ValidationError):
        DepartmentIn(code="X", name="Nom")


@pytest.mark.parametrize("key,value,ok", [
    ("security.session_minutes", 60, True),
    ("security.session_minutes", 2, False),
    ("security.session_minutes", "60", False),
    ("security.session_minutes", True, False),
    ("monitoring.simulator_enabled", False, True),
    ("monitoring.simulator_enabled", "yes", False),
    ("company.name", "Acme", True),
    ("company.name", "", False),
    ("unknown.key", {"any": 1}, True),
])
def test_setting_validation(key, value, ok):
    assert (validate_setting(key, value) is None) is ok


def test_defaults_are_valid():
    for key, value, *_ in DEFAULT_SETTINGS:
        assert validate_setting(key, value) is None, key
