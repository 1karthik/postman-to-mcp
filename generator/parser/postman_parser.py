import json
import re
import uuid
from pathlib import Path
from typing import Optional

from generator.models import (
    ApiEndpoint,
    AuthConfig,
    Header,
    PathParam,
    PostmanCollectionData,
    QueryParam,
    RequestBody,
)


def parse_postman_collection(path: str | Path) -> PostmanCollectionData:
    """Parse a Postman v2.1 collection JSON file into the internal model."""
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))

    if "collection" in raw:
        raw = raw["collection"]

    info = raw.get("info", {})
    collection_name = info.get("name", "Unnamed Collection")
    collection_desc = info.get("description", None)

    raw_vars = raw.get("variable", [])
    variables = {v["key"]: _resolve_variable_value(v) for v in raw_vars}

    collection_auth = _parse_auth(raw.get("auth"))

    base_url = _extract_base_url(raw.get("item", []), variables)

    endpoints = []
    _walk_items(raw.get("item", []), endpoints, variables, collection_auth)

    return PostmanCollectionData(
        name=collection_name,
        description=collection_desc,
        base_url=base_url,
        endpoints=endpoints,
        variables=variables,
        auth=collection_auth,
    )


def _resolve_variable_value(v: dict) -> str:
    val = v.get("value", "")
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, dict):
        return json.dumps(val)
    return str(val)


def _extract_base_url(items: list, variables: dict) -> Optional[str]:
    """Try to find the base URL from items, falling back to variable lookup."""
    candidates = set()
    for item in items:
        url_obj = _get_url_obj(item)
        if url_obj and "raw" in url_obj:
            raw = url_obj["raw"]
            match = re.match(r"^(https?://[^/]+)", raw)
            if match:
                candidates.add(match.group(1))
    return max(candidates, key=len) if candidates else None


def _get_url_obj(item: dict) -> Optional[dict]:
    req = item.get("request", {})
    url = req.get("url", {})
    if isinstance(url, str):
        return {"raw": url}
    return url if isinstance(url, dict) else None


def _walk_items(
    items: list,
    endpoints: list,
    variables: dict,
    collection_auth: Optional[AuthConfig],
    parent_name: str = "",
):
    for item in items:
        name = item.get("name", "Unnamed")
        full_name = f"{parent_name} / {name}".strip(" /") if parent_name else name

        if "item" in item:
            _walk_items(
                item["item"], endpoints, variables, collection_auth, full_name
            )
            continue

        endpoint = _parse_request(item, full_name, variables, collection_auth)
        if endpoint:
            endpoints.append(endpoint)


def _parse_request(
    item: dict,
    full_name: str,
    variables: dict,
    collection_auth: Optional[AuthConfig],
) -> Optional[ApiEndpoint]:
    request = item.get("request")
    if not request:
        return None

    method = request.get("method", "GET").upper()
    url_obj = request.get("url", {})

    if isinstance(url_obj, str):
        raw_url = url_obj
        url_obj = {"raw": raw_url}
    else:
        raw_url = url_obj.get("raw", "")

    raw_url = _substitute_vars(raw_url, variables)

    path_parts = []
    query_parts = [] if isinstance(url_obj, dict) else None

    if isinstance(url_obj, dict):
        raw_path = url_obj.get("path", [])
        if isinstance(raw_path, list):
            path_parts = [str(p) for p in raw_path]
        elif isinstance(raw_path, str):
            path_parts = [raw_path]

        query_list = url_obj.get("query", [])
        if query_list:
            query_parts = []
            for q in query_list:
                disabled = q.get("disabled", False)
                if disabled:
                    continue
                query_parts.append(
                    QueryParam(
                        name=q.get("key", ""),
                        value=q.get("value"),
                        description=q.get("description"),
                        required=q.get("required", False),
                    )
                )

    path = _build_path(path_parts, variables)

    headers = []
    raw_headers = request.get("header", [])
    for h in raw_headers:
        if h.get("disabled", False):
            continue
        headers.append(
            Header(
                key=h.get("key", ""),
                value=_substitute_vars(h.get("value", ""), variables),
                description=h.get("description"),
            )
        )

    path_params = _extract_path_params(path)

    body = None
    body_data = request.get("body", {})
    if body_data and body_data.get("mode"):
        mode = body_data["mode"]
        content_type = None
        for h in headers:
            if h.key.lower() == "content-type":
                content_type = h.value
                break
        if mode == "raw":
            raw_body = body_data.get("raw", "")
            try:
                parsed_body = json.loads(raw_body)
            except (json.JSONDecodeError, TypeError):
                parsed_body = raw_body
            body = RequestBody(
                content_type=content_type or "application/json",
                example=parsed_body,
            )
        elif mode == "urlencoded":
            form_data = {}
            for param in body_data.get("urlencoded", []):
                if not param.get("disabled", False):
                    form_data[param["key"]] = param.get("value", "")
            body = RequestBody(
                content_type=content_type or "application/x-www-form-urlencoded",
                example=form_data,
            )

    auth = _parse_auth(request.get("auth")) or collection_auth

    endpoint_id = _make_endpoint_id(method, path)

    return ApiEndpoint(
        id=endpoint_id,
        name=full_name,
        method=method,
        url=raw_url,
        path=path,
        headers=headers,
        query_params=query_parts or [],
        path_params=path_params,
        request_body=body,
        auth=auth,
        description=item.get("description") or request.get("description"),
    )


def _parse_auth(auth_data: Optional[dict]) -> Optional[AuthConfig]:
    if not auth_data:
        return None
    auth_type = auth_data.get("type", "noauth")
    attrs = {}
    for attr in auth_data.get(auth_type, []):
        attrs[attr.get("key", "")] = attr.get("value", "")

    if auth_type == "bearer":
        return AuthConfig(
            type="bearer",
            key="Authorization",
            value=f"Bearer {attrs.get('token', '')}",
            added_to="header",
        )
    if auth_type == "apikey":
        add_to = attrs.get("in", "header")
        return AuthConfig(
            type="apikey",
            key=attrs.get("key", "X-API-Key"),
            value=attrs.get("value", ""),
            added_to=add_to,
        )
    if auth_type == "basic":
        return AuthConfig(
            type="basic",
            key="Authorization",
            value=f"Basic {attrs.get('username', '')}:{attrs.get('password', '')}",
            added_to="header",
        )
    return AuthConfig(type=auth_type)


def _substitute_vars(text: str, variables: dict) -> str:
    def _replace(match):
        var_name = match.group(1)
        return variables.get(var_name, match.group(0))

    return re.sub(r"\{\{(\w+)\}\}", _replace, text)


def _build_path(path_parts: list[str], variables: dict) -> str:
    if not path_parts:
        return "/"
    segments = []
    for part in path_parts:
        part = _substitute_vars(part, variables)
        segments.append(part)
    path = "/" + "/".join(segments)
    path = re.sub(r"/+", "/", path)
    return path or "/"


def _extract_path_params(path: str) -> list[PathParam]:
    params = []
    for match in re.finditer(r":(\w+)", path):
        params.append(PathParam(name=match.group(1), required=True))
    return params


def _make_endpoint_id(method: str, path: str) -> str:
    path_clean = re.sub(r":[^/]+", "_param", path.strip("/"))
    path_clean = re.sub(r"[^a-zA-Z0-9_]", "_", path_clean)
    path_clean = re.sub(r"_+", "_", path_clean).strip("_").lower()
    return f"{method.lower()}_{path_clean}" if path_clean else method.lower()
