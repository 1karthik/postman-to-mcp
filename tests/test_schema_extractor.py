"""Tests for the Schema Extractor."""

from generator.parser.schema_extractor import (
    infer_schema_from_example,
    schema_to_pydantic_field,
)


def test_infer_string():
    schema = infer_schema_from_example("hello")
    assert schema == {"type": "string"}


def test_infer_integer():
    schema = infer_schema_from_example(42)
    assert schema == {"type": "integer"}


def test_infer_boolean():
    schema = infer_schema_from_example(True)
    assert schema == {"type": "boolean"}


def test_infer_list():
    schema = infer_schema_from_example([1, 2, 3])
    assert schema["type"] == "array"
    assert schema["items"]["type"] == "integer"


def test_infer_object():
    schema = infer_schema_from_example({"name": "Alice", "age": 30})
    assert schema["type"] == "object"
    assert "name" in schema["properties"]
    assert "age" in schema["properties"]
    assert "name" in schema["required"]


def test_infer_nested():
    example = {"user": {"name": "Alice", "tags": ["admin"]}}
    schema = infer_schema_from_example(example)
    assert schema["type"] == "object"
    assert schema["properties"]["user"]["type"] == "object"
    assert schema["properties"]["user"]["properties"]["tags"]["type"] == "array"


def test_schema_to_pydantic_string():
    result = schema_to_pydantic_field({"type": "string"})
    assert result == "str"


def test_schema_to_pydantic_integer():
    result = schema_to_pydantic_field({"type": "integer"})
    assert result == "int"


def test_schema_to_pydantic_array():
    result = schema_to_pydantic_field({
        "type": "array",
        "items": {"type": "string"},
    })
    assert result == "list[str]"


def test_infer_json_string():
    schema = infer_schema_from_example('{"key": "value"}')
    assert schema["type"] == "object"
    assert "key" in schema["properties"]
