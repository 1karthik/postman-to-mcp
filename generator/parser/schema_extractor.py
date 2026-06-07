import json
import re
from typing import Any, Optional

from generator.utils.naming import to_python_var

VAR_PATTERN = re.compile(r"\{\{([\w-]+)\}\}")


def extract_body_config(example: Any) -> dict:
    """Extract body params and construction code from Postman body example.

    Recognizes Postman ``{{var}}`` placeholders and converts them into
    tool function parameters. Hardcoded values remain as literals.

    Returns a dict with:
    - params: ordered list of Python-safe variable names for tool parameters
    - code: Python code string for body construction (dict literal or f-string)
    - is_json: True when body is a JSON object (sent as ``json=``)
    """
    if isinstance(example, dict):
        vars_found: list[str] = []
        code = _render_dict(example, vars_found)
        return {"params": vars_found, "code": code, "is_json": True}
    if isinstance(example, list):
        vars_found: list[str] = []
        code = _render_list(example, vars_found)
        return {"params": vars_found, "code": code, "is_json": True}
    if isinstance(example, str):
        raw_vars = list(dict.fromkeys(VAR_PATTERN.findall(example)))
        if raw_vars:
            var_names = [to_python_var(v) for v in raw_vars]
            template = example
            for raw_var, py_name in zip(raw_vars, var_names):
                template = template.replace("{{" + raw_var + "}}", "{" + py_name + "}")
            code = f"f{repr(template)}"
        else:
            code = repr(example)
            var_names = []
        return {"params": var_names, "code": code, "is_json": False}
    return {"params": [], "code": repr(example), "is_json": True}


def _render_dict(d: dict, vars_found: list[str]) -> str:
    if not d:
        return "{}"
    lines = ["{"]
    for key, val in d.items():
        lines.append(f"    {repr(str(key))}: {_render_value(val, vars_found)},")
    lines.append("}")
    return "\n".join(lines)


def _render_list(lst: list, vars_found: list[str]) -> str:
    if not lst:
        return "[]"
    lines = ["["]
    for val in lst:
        lines.append(f"    {_render_value(val, vars_found)},")
    lines.append("]")
    return "\n".join(lines)


def _render_value(val: Any, vars_found: list[str]) -> str:
    if isinstance(val, dict):
        return _render_dict(val, vars_found)
    if isinstance(val, list):
        return _render_list(val, vars_found)
    if isinstance(val, str):
        m = VAR_PATTERN.fullmatch(val.strip())
        if m:
            var_name = to_python_var(m.group(1))
            if var_name not in vars_found:
                vars_found.append(var_name)
            return var_name
        return repr(val)
    if isinstance(val, bool):
        return "True" if val else "False"
    if val is None:
        return "None"
    return repr(val)


def infer_schema_from_example(example: Any) -> dict:
    """Infer a JSON schema from an example value."""
    if example is None:
        return {"type": "null"}
    if isinstance(example, bool):
        return {"type": "boolean"}
    if isinstance(example, int):
        return {"type": "integer"}
    if isinstance(example, float):
        return {"type": "number"}
    if isinstance(example, str):
        try:
            parsed = json.loads(example)
            return infer_schema_from_example(parsed)
        except (json.JSONDecodeError, TypeError):
            return {"type": "string"}
    if isinstance(example, list):
        items = {}
        for item in example[:3]:
            item_schema = infer_schema_from_example(item)
            if items:
                items = _merge_schemas(items, item_schema)
            else:
                items = item_schema
        return {"type": "array", "items": items}
    if isinstance(example, dict):
        properties = {}
        required = []
        for key, val in example.items():
            properties[key] = infer_schema_from_example(val)
            required.append(key)
        return {
            "type": "object",
            "properties": properties,
            "required": required,
        }
    return {"type": "string"}


def schema_to_pydantic_field(schema: dict, field_name: str = "") -> str:
    """Convert a JSON schema snippet to a Pydantic field type string."""
    type_map = {
        "string": "str",
        "integer": "int",
        "number": "float",
        "boolean": "bool",
        "null": "None",
    }
    schema_type = schema.get("type", "string")
    if isinstance(schema_type, list):
        non_null = [t for t in schema_type if t != "null"]
        schema_type = non_null[0] if non_null else "string"
    if schema_type == "object" and "properties" in schema:
        fields = []
        for prop_name, prop_schema in schema.get("properties", {}).items():
            prop_type = schema_to_pydantic_field(prop_schema, prop_name)
            is_required = prop_name in schema.get("required", [])
            if not is_required:
                prop_type = f"Optional[{prop_type}]"
            fields.append(f"    {prop_name}: {prop_type}")
        class_name = _snake_to_pascal(field_name) if field_name else "BodyModel"
        return f"{class_name}\n" + "\n".join(fields)
    if schema_type == "array":
        items = schema.get("items", {})
        item_type = schema_to_pydantic_field(items)
        return f"list[{item_type}]"
    return type_map.get(schema_type, "Any")


def _merge_schemas(a: dict, b: dict) -> dict:
    """Merge two schemas, preferring the more specific one."""
    if a == b:
        return a
    if a.get("type") == b.get("type"):
        if a["type"] == "object":
            props = {**a.get("properties", {}), **b.get("properties", {})}
            req = list(set(a.get("required", []) + b.get("required", [])))
            return {"type": "object", "properties": props, "required": req}
        return a
    return {"type": "string"}


def _snake_to_pascal(name: str) -> str:
    return "".join(word.capitalize() for word in name.replace("-", "_").split("_"))
