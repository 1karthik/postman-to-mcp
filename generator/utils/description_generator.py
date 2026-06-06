"""Generates human-readable MCP tool descriptions from API endpoints.

Works in three modes:
1. Deterministic (no deps) — parses method + path into a readable sentence
2. OpenAI — uses GPT models for rich descriptions
3. Ollama — uses local models via langchain-ollama
"""

import logging
import re
from typing import Optional

from generator.models import ApiEndpoint

logger = logging.getLogger(__name__)

# ── Verb maps ──────────────────────────────────────────────────────────────

_ACTION_VERBS: dict[str, str] = {
    "GET": "Retrieve",
    "POST": "Create",
    "PUT": "Update",
    "PATCH": "Update",
    "DELETE": "Delete",
    "HEAD": "Check",
    "OPTIONS": "Get options for",
}

_PLURAL_ENDINGS = ("s", "es", "ies", "list", "data", "items", "entries")


def _singularize(word: str) -> str:
    """Rough singularization for English nouns."""
    w = word.lower()
    if w.endswith("ies") and len(w) > 4:
        return word[:-3] + "y"
    if w.endswith("ses") or w.endswith("xes") or w.endswith("ches") or w.endswith("shes"):
        return word[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return word[:-1]
    return word


def _is_plural(word: str) -> bool:
    return any(word.lower().endswith(e) for e in _PLURAL_ENDINGS)


# ── Deterministic description generator ────────────────────────────────────


_SKIP_PREFIXES = ("api", "v1", "v2", "v3", "v4", "rest", "public", "private")


def _resource_name(path: str) -> str:
    """Extract the main resource name from a URL path (singular)."""
    segments = [s for s in path.strip("/").split("/") if s and not s.startswith(":")]
    # Skip version/API prefixes
    while segments and segments[0].lower() in _SKIP_PREFIXES:
        segments.pop(0)
    raw = segments[0].replace("-", " ").replace("_", " ") if segments else "resource"
    return _singularize(raw)


def _path_params(path: str) -> list[str]:
    return [s.lstrip(":") for s in path.split("/") if s.startswith(":")]


def generate_description(endpoint: ApiEndpoint) -> str:
    """Deterministic description from method + path. No LLM needed.

    Examples:
      GET    /users          → "Retrieve all users"
      POST   /users          → "Create a new user"
      GET    /users/:id      → "Retrieve a user by id"
      PUT    /users/:id      → "Update a user by id"
      DELETE /users/:id      → "Delete a user by id"
      GET    /items?status=x → "Retrieve all items (filtered by status)"
    """
    resource = _resource_name(endpoint.path)
    params = _path_params(endpoint.path)
    query = endpoint.query_params or []
    last_seg = endpoint.path.strip("/").split("/")[-1] if endpoint.path.strip("/") else ""
    is_plural_list = _is_plural(last_seg)
    has_params = bool(params)

    method = endpoint.method

    if method == "GET":
        if has_params:
            ident = params[0].replace("-", " ").replace("_", " ")
            desc = f"Retrieve a {resource} by {ident}"
        elif is_plural_list:
            desc = f"Retrieve all {resource}s"
        else:
            desc = f"Retrieve a {resource}"

    elif method == "POST":
        desc = f"Create a new {resource}"

    elif method in ("PUT", "PATCH"):
        if has_params:
            ident = params[0].replace("-", " ").replace("_", " ")
            desc = f"Update a {resource} by {ident}"
        else:
            desc = f"Update a {resource}"

    elif method == "DELETE":
        if has_params:
            ident = params[0].replace("-", " ").replace("_", " ")
            desc = f"Delete a {resource} by {ident}"
        else:
            desc = f"Delete a {resource}"

    else:
        desc = f"{method} {resource}"

    if query:
        filters = ", ".join(q.name for q in query[:3])
        desc += f" (filtered by {filters})"

    if len(desc) > 120:
        desc = desc[:117] + "..."

    return desc


# ── LLM-backed description generators ─────────────────────────────────────


def generate_description_openai(
    endpoint: ApiEndpoint,
    api_key: str,
    model: str = "gpt-4o-mini",
    base_url: Optional[str] = None,
) -> Optional[str]:
    """Use OpenAI to generate a richer description."""
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key, base_url=base_url)
        prompt = _build_llm_prompt(endpoint)
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=80,
            temperature=0.3,
        )
        text = response.choices[0].message.content.strip().strip('"').strip("'")
        return text[:200] if text else None
    except Exception as e:
        logger.warning("OpenAI description failed: %s", e)
        return None


def generate_description_ollama(
    endpoint: ApiEndpoint,
    model: str = "qwen2.5-coder:7b",
    base_url: str = "http://localhost:11434",
) -> Optional[str]:
    """Use local Ollama model to generate a description."""
    try:
        from langchain_ollama import ChatOllama

        llm = ChatOllama(model=model, base_url=base_url)
        prompt = _build_llm_prompt(endpoint)
        result = llm.invoke(prompt)
        text = result.content.strip().strip('"').strip("'")
        return text[:200] if text else None
    except Exception as e:
        logger.warning("Ollama description failed: %s", e)
        return None


# ── Prompt builder ─────────────────────────────────────────────────────────


def _build_llm_prompt(endpoint: ApiEndpoint) -> str:
    params = []
    for p in endpoint.path_params:
        params.append(f"- {p.name} (path parameter)")
    for q in endpoint.query_params:
        params.append(f"- {q.name} (query parameter{' — required' if q.required else ''})")
    params_section = "\n".join(params) if params else "  None"

    return (
        f"Generate a concise single-line description (max 120 chars) for this API endpoint.\n"
        f"Describe what it does as an MCP tool.\n\n"
        f"Method: {endpoint.method}\n"
        f"Path: {endpoint.path}\n"
        f"Name: {endpoint.name}\n"
        f"Parameters:\n{params_section}\n\n"
        f"Description:"
    )


# ── Orchestrator ───────────────────────────────────────────────────────────


def generate_description_for_endpoint(
    endpoint: ApiEndpoint,
    use_openai: bool = False,
    openai_api_key: Optional[str] = None,
    openai_model: str = "gpt-4o-mini",
    use_ollama: bool = False,
    ollama_model: str = "qwen2.5-coder:7b",
    ollama_base_url: str = "http://localhost:11434",
) -> str:
    """Generate the best available description for an endpoint.

    Priority:
      1. OpenAI (if configured)
      2. Ollama (if configured)
      3. Deterministic (always available)
    """
    if use_openai and openai_api_key:
        desc = generate_description_openai(endpoint, openai_api_key, openai_model)
        if desc:
            return desc

    if use_ollama:
        desc = generate_description_ollama(endpoint, ollama_model, ollama_base_url)
        if desc:
            return desc

    return generate_description(endpoint)


def generate_descriptions_for_collection(
    endpoints: list[ApiEndpoint],
    use_openai: bool = False,
    openai_api_key: Optional[str] = None,
    openai_model: str = "gpt-4o-mini",
    use_ollama: bool = False,
    ollama_model: str = "qwen2.5-coder:7b",
    ollama_base_url: str = "http://localhost:11434",
) -> dict[str, str]:
    """Generate descriptions for all endpoints in a collection."""
    descriptions: dict[str, str] = {}
    for ep in endpoints:
        desc = generate_description_for_endpoint(
            ep, use_openai, openai_api_key, openai_model,
            use_ollama, ollama_model, ollama_base_url,
        )
        descriptions[ep.id] = desc
    return descriptions
