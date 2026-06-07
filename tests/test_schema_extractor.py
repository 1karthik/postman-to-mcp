"""Tests for the Schema Extractor."""

from generator.parser.schema_extractor import (
    extract_body_config,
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


# --- extract_body_config tests ---

def test_body_config_json_with_vars():
    example = {"name": "{{user_name}}", "age": 30}
    result = extract_body_config(example)
    assert result["params"] == ["user_name"]
    assert result["is_json"] is True
    assert "user_name" in result["code"]
    assert "30" in result["code"]


def test_body_config_json_without_vars():
    example = {"name": "Alice", "age": 30}
    result = extract_body_config(example)
    assert result["params"] == []
    assert result["is_json"] is True


def test_body_config_json_nested_vars():
    example = {"user": {"name": "{{user_name}}", "role": "admin"}, "meta": {"source": "{{source}}"}}
    result = extract_body_config(example)
    assert sorted(result["params"]) == ["source", "user_name"]
    assert result["is_json"] is True


def test_body_config_xml_with_vars():
    example = "<user><name>{{user_name}}</name><age>{{age}}</age></user>"
    result = extract_body_config(example)
    assert sorted(result["params"]) == ["age", "user_name"]
    assert result["is_json"] is False
    assert "{user_name}" in result["code"]
    assert "{age}" in result["code"]


def test_body_config_xml_without_vars():
    example = "<user><name>Alice</name></user>"
    result = extract_body_config(example)
    assert result["params"] == []
    assert result["is_json"] is False


def test_body_config_list():
    example = ["{{item}}", "fixed"]
    result = extract_body_config(example)
    assert result["params"] == ["item"]
    assert result["is_json"] is True
    assert "item" in result["code"]
    assert "fixed" in result["code"]
