import logging
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader

from generator.models import PostmanCollectionData, RuntimeConfig
from generator.parser.schema_extractor import extract_body_config
from generator.utils.description_generator import generate_description
from generator.utils.naming import get_jinja2_filters

logger = logging.getLogger(__name__)

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"


def _get_template_env() -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    for name, func in get_jinja2_filters().items():
        env.filters[name] = func
    return env


def _prepare_context(
    collection: PostmanCollectionData,
    runtime: RuntimeConfig,
    llm_descriptions: Optional[dict[str, str]] = None,
) -> dict:
    """Build the Jinja2 template context from collection + runtime data."""
    llm_descriptions = llm_descriptions or {}

    endpoints = []
    for ep in collection.endpoints:
        ep_dict = ep.model_dump(exclude_none=True)
        # Priority: LLM description > Postman description > deterministic gen > name
        ep_dict["description"] = (
            llm_descriptions.get(ep.id)
            or ep.description
            or generate_description(ep)
            or ep.name
        )
        ep_dict["id"] = ep.id

        # Extract body params from {{var}} placeholders
        body = ep.request_body
        if body and body.example:
            ct = (body.content_type or "").lower()
            if any(k in ct for k in ("json", "xml", "+xml", "text")):
                body_config = extract_body_config(body.example)
                ep_dict["request_body"] = {
                    "content_type": body.content_type,
                    "params": body_config["params"],
                    "code": body_config["code"],
                    "is_json": body_config["is_json"],
                }
            else:
                ep_dict["request_body"] = None
        else:
            ep_dict["request_body"] = None
        endpoints.append(ep_dict)

    # Determine auth features
    has_bearer = any(
        ep.auth and ep.auth.type == "bearer" for ep in collection.endpoints
    ) or (collection.auth and collection.auth.type == "bearer")
    has_api_key = any(
        ep.auth and ep.auth.type == "apikey" for ep in collection.endpoints
    ) or (collection.auth and collection.auth.type == "apikey")
    has_pfx = bool(runtime.pfx_path)
    has_pem = bool(runtime.cert_path)

    if runtime.bearer_token:
        has_bearer = True
    if runtime.api_key:
        has_api_key = True

    return {
        "collection_name": collection.name,
        "base_url": runtime.base_url or collection.base_url or "",
        "endpoints": endpoints,
        "has_bearer": has_bearer,
        "has_api_key": has_api_key,
        "has_pfx": has_pfx,
        "has_pem": has_pem,
        # Actual runtime values for .env and config
        "runtime_pfx_path": runtime.pfx_path or "",
        "runtime_pfx_password": runtime.pfx_password or "",
        "runtime_bearer_token": runtime.bearer_token or "",
        "runtime_api_key": runtime.api_key or "",
        "runtime_cert_path": runtime.cert_path or "",
        "runtime_key_path": runtime.key_path or "",
        "runtime_ca_bundle": runtime.ca_bundle_path or "",
    }


def generate_mcp_server(
    collection: PostmanCollectionData,
    runtime: RuntimeConfig,
    output_dir: str | Path,
    llm_descriptions: Optional[dict[str, str]] = None,
):
    """Generate the MCP server project files from templates."""
    output_dir = Path(output_dir)
    mcp_dir = output_dir / "mcp_server"
    mcp_dir.mkdir(parents=True, exist_ok=True)

    ctx = _prepare_context(collection, runtime, llm_descriptions)
    env = _get_template_env()

    files_to_generate = [
        ("mcp_server.py.j2", mcp_dir / "server.py"),
        ("http_client.py.j2", mcp_dir / "http_client.py"),
        ("config.py.j2", mcp_dir / "config.py"),
    ]

    for template_name, output_path in files_to_generate:
        template = env.get_template(template_name)
        content = template.render(**ctx)
        output_path.write_text(content, encoding="utf-8")
        logger.info("Generated %s", output_path)

    # Generate __init__.py
    init_path = mcp_dir / "__init__.py"
    init_path.write_text("", encoding="utf-8")
    logger.info("Generated %s", init_path)

    # Generate .env
    env_template = env.get_template("env.j2")
    env_content = env_template.render(**ctx)
    env_path = output_dir / ".env"
    env_path.write_text(env_content, encoding="utf-8")
    logger.info("Generated %s", env_path)

    # Generate requirements.txt
    req_template = env.get_template("requirements.txt.j2")
    req_content = req_template.render(**ctx)
    req_path = output_dir / "requirements.txt"
    req_path.write_text(req_content, encoding="utf-8")
    logger.info("Generated %s", req_path)

    # Generate Dockerfile
    docker_template = env.get_template("Dockerfile.j2")
    docker_content = docker_template.render(**ctx)
    docker_path = output_dir / "Dockerfile"
    docker_path.write_text(docker_content, encoding="utf-8")
    logger.info("Generated %s", docker_path)

    # Generate docker-compose.yml
    compose_template = env.get_template("docker-compose.yml.j2")
    compose_content = compose_template.render(**ctx)
    compose_path = output_dir / "docker-compose.yml"
    compose_path.write_text(compose_content, encoding="utf-8")
    logger.info("Generated %s", compose_path)

    # Generate README.md
    readme_template = env.get_template("README.md.j2")
    readme_content = readme_template.render(**ctx)
    readme_path = output_dir / "README.md"
    readme_path.write_text(readme_content, encoding="utf-8")
    logger.info("Generated %s", readme_path)
