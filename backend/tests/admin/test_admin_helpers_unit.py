from enum import StrEnum
from uuid import uuid4

import pytest
from pydantic import BaseModel, ValidationError

from backend.domain.names import normalize_person_name
from backend.schemas.admin.text_fields import CodeText, NameText, OptionalText
from backend.services.admin.common import jsonable


class Sample(BaseModel):
    name: NameText
    code: CodeText
    note: OptionalText = None


def test_text_fields_are_cleaned():
    sample = Sample(name="  Awa   Ngono ", code=" sdia  ia ", note="   ")
    assert sample.name == "Awa Ngono"
    assert sample.code == "SDIA_IA"
    assert sample.note is None


def test_name_requires_two_useful_characters():
    with pytest.raises(ValidationError):
        Sample(name="  a  ", code="X")


def test_normalize_person_name():
    assert normalize_person_name("  Dr  Éric   NANA ") == "dr eric nana"


def test_jsonable_converts_uuid_and_enums():
    class Color(StrEnum):
        RED = "red"

    identifier = uuid4()
    assert jsonable({"id": identifier, "color": Color.RED, "n": 1}) == {
        "id": str(identifier),
        "color": "red",
        "n": 1,
    }
