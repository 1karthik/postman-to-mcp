from typing import Optional

from generator.models import AuthConfig


def normalize_auth(auth: Optional[AuthConfig], runtime_vars: dict) -> AuthConfig:
    """Apply runtime variables to override or fill in auth credentials."""
    if not auth:
        return AuthConfig(type="noauth")

    auth = auth.model_copy(deep=True)

    if auth.type == "bearer":
        token = runtime_vars.get("bearer_token") or runtime_vars.get("token")
        if token:
            auth.value = f"Bearer {token}"
        elif auth.value:
            auth.value = _substitute(auth.value, runtime_vars)

    elif auth.type == "apikey":
        api_key = runtime_vars.get("api_key") or runtime_vars.get("apikey")
        if api_key:
            auth.value = api_key
        elif auth.value:
            auth.value = _substitute(auth.value, runtime_vars)

    elif auth.type == "basic":
        username = runtime_vars.get("username", "")
        password = runtime_vars.get("password", "")
        if username and password:
            import base64
            raw = f"{username}:{password}"
            auth.value = f"Basic {base64.b64encode(raw.encode()).decode()}"
        elif auth.value:
            auth.value = _substitute(auth.value, runtime_vars)

    return auth


def _substitute(text: str, vars_dict: dict) -> str:
    import re

    def _replace(match):
        return vars_dict.get(match.group(1), match.group(0))

    return re.sub(r"\{\{(\w+)\}\}", _replace, text)


def auth_to_headers(auth: Optional[AuthConfig]) -> list[dict[str, str]]:
    """Convert auth config to request header dicts."""
    if not auth or auth.type == "noauth":
        return []
    if auth.type in ("bearer", "apikey", "basic"):
        return [{"key": auth.key or "Authorization", "value": auth.value or ""}]
    return []
