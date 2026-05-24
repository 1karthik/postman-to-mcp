import logging
import shutil
from pathlib import Path
from typing import Optional

from generator.models import PostmanCollectionData, RuntimeConfig
from generator.generator.mcp_generator import generate_mcp_server
from generator.generator.chat_agent_generator import generate_chat_agent

logger = logging.getLogger(__name__)


def generate_project(
    collection: PostmanCollectionData,
    runtime: RuntimeConfig,
    output_dir: str | Path = "./generated_project",
    llm_descriptions: Optional[dict[str, str]] = None,
    llm_model: str = "qwen2.5-coder:7b",
    llm_base_url: str = "http://localhost:11434",
    copy_certs: bool = True,
) -> Path:
    """Generate the complete project: MCP server + chat agent + config files."""
    output_dir = Path(output_dir)

    # Clean output directory
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Create certs directory
    certs_dir = output_dir / "certs"
    certs_dir.mkdir(exist_ok=True)

    # Copy certificate if provided
    if copy_certs and runtime.pfx_path:
        pfx_src = Path(runtime.pfx_path)
        if pfx_src.exists():
            shutil.copy2(pfx_src, certs_dir / pfx_src.name)
            runtime.pfx_path = f"./certs/{pfx_src.name}"
            logger.info("Copied PFX certificate to %s", certs_dir)

    if copy_certs and runtime.ca_bundle_path:
        ca_src = Path(runtime.ca_bundle_path)
        if ca_src.exists():
            shutil.copy2(ca_src, certs_dir / ca_src.name)
            runtime.ca_bundle_path = f"./certs/{ca_src.name}"
            logger.info("Copied CA bundle to %s", certs_dir)

    # Generate MCP server
    logger.info("Generating MCP server...")
    generate_mcp_server(collection, runtime, output_dir, llm_descriptions)

    # Generate chat agent
    logger.info("Generating chat agent...")
    generate_chat_agent(collection, output_dir, llm_model, llm_base_url)

    logger.info("Project generated at %s", output_dir.resolve())
    return output_dir.resolve()
