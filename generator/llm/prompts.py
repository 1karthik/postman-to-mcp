# Prompt templates for LLM-assisted tasks


TOOL_DESCRIPTION_PROMPT = """You are generating descriptions for API tools in an MCP server.

For the following API endpoint, generate a concise one-line description
(under 120 characters) that explains what this tool does.

Endpoint: {method} {path}
Name: {name}
{parameters_section}

Respond with ONLY the description text, no extra text."""

TOOL_NAME_SUGGESTION_PROMPT = """Suggest a concise snake_case function name for this API endpoint:

Method: {method}
Path: {path}
Name: {name}

The name should be descriptive and follow Python conventions (snake_case).
Respond with ONLY the function name, nothing else."""

REPAIR_PROMPT = """The generated MCP server encountered an error. Analyze the error and suggest a fix.

Error: {error}
Tool: {tool_name}
Collection endpoint: {method} {path}

Possible issues:
- SSL/TLS certificate configuration
- Authentication missing or wrong
- Schema type mismatch
- Incorrect URL/path
- Missing required parameters

Suggest a specific fix. Respond with only the fix instruction, no extra text."""

CODE_REFINEMENT_PROMPT = """Review and refine this Python MCP tool function:

```python
{code}
```

Focus on:
1. Correct parameter types
2. Proper error handling
3. Following MCP best practices

Return the improved version of the function only."""


def build_description_prompt(
    method: str, path: str, name: str, params: list[dict] | None = None
) -> str:
    """Build a prompt for generating a tool description."""
    params_section = "Parameters:"
    if params:
        for p in params:
            params_section += f"\n- {p.get('name', '?')}: {p.get('type', 'string')}"
    else:
        params_section += "\n  None"

    return TOOL_DESCRIPTION_PROMPT.format(
        method=method,
        path=path,
        name=name,
        parameters_section=params_section,
    )


def build_name_suggestion_prompt(method: str, path: str, name: str) -> str:
    return TOOL_NAME_SUGGESTION_PROMPT.format(
        method=method, path=path, name=name
    )


def build_repair_prompt(
    error: str, tool_name: str, method: str, path: str
) -> str:
    return REPAIR_PROMPT.format(
        error=error, tool_name=tool_name, method=method, path=path
    )


def build_refinement_prompt(code: str) -> str:
    return CODE_REFINEMENT_PROMPT.format(code=code)
