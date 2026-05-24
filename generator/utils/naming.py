import re


def to_python_var(name: str) -> str:
    """Convert any string to a valid Python variable name (snake_case)."""
    name = re.sub(r"[^a-zA-Z0-9_ ]", "_", name)
    name = re.sub(r"[\s-]+", "_", name.strip())
    name = re.sub(r"_+", "_", name).strip("_").lower()
    if name and name[0].isdigit():
        name = f"_{name}"
    return name or "_param"


def to_pascal_case(name: str) -> str:
    """Convert snake_case or kebab-case to PascalCase."""
    return "".join(word.capitalize() for word in re.split(r"[-_ ]", name) if word)


def to_snake_case(name: str) -> str:
    """Convert CamelCase or kebab-case to snake_case."""
    name = re.sub(r"([A-Z])", r"_\1", name)
    name = re.sub(r"[- ]", "_", name)
    return re.sub(r"_+", "_", name).strip("_").lower()


def schema_type_to_python(schema: dict) -> str:
    """Convert JSON schema type to Python type annotation string."""
    type_map = {
        "string": "str",
        "integer": "int",
        "number": "float",
        "boolean": "bool",
        "null": "None",
        "array": "list",
        "object": "dict",
    }
    t = schema.get("type", "string")
    if isinstance(t, list):
        non_null = [x for x in t if x != "null"]
        t = non_null[0] if non_null else "string"
    py_type = type_map.get(t, "Any")

    if t == "array":
        items = schema.get("items", {})
        item_type = schema_type_to_python(items)
        return f"list[{item_type}]"

    return py_type


def to_pascal_case_filter(name: str) -> str:
    """Jinja2 filter: convert to PascalCase."""
    return to_pascal_case(name)


def to_snake_case_filter(name: str) -> str:
    """Jinja2 filter: convert to snake_case."""
    return to_snake_case(name)


def to_python_var_filter(name: str) -> str:
    """Jinja2 filter: convert to valid Python variable name."""
    return to_python_var(name)


def to_python_type_filter(schema: dict) -> str:
    """Jinja2 filter: convert JSON schema to Python type."""
    return schema_type_to_python(schema)


def get_jinja2_filters() -> dict:
    """Return all custom Jinja2 filters for use in templates."""
    return {
        "to_python_var": to_python_var_filter,
        "to_pascal_case": to_pascal_case_filter,
        "to_snake_case": to_snake_case_filter,
        "to_python_type": to_python_type_filter,
    }
