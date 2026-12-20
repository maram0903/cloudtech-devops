import pytest
from pydantic import ValidationError

from app.schemas import EmployeeIn, SkillLevel


def _base(**kw):
    data = {"first_name": "Ali", "last_name": "Ben Ali", "email": "ali@example.com", "job_title": "Ingénieur"}
    data.update(kw)
    return data


def test_valid_employee():
    e = EmployeeIn(**_base(phone="+216 71 000 000"))
    assert e.status == "active"


@pytest.mark.parametrize("override", [
    {"email": "pas-un-email"},
    {"first_name": ""},
    {"status": "retired"},
    {"phone": "abc"},
    {"job_title": "X"},
])
def test_invalid_employee(override):
    with pytest.raises(ValidationError):
        EmployeeIn(**_base(**override))


def test_skill_level_bounds():
    assert SkillLevel(skill_id=1, level=5).level == 5
    with pytest.raises(ValidationError):
        SkillLevel(skill_id=1, level=6)
    with pytest.raises(ValidationError):
        SkillLevel(skill_id=1, level=0)
