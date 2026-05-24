import logging
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from generator.models import PostmanCollectionData
from generator.utils.naming import get_jinja2_filters

logger = logging.getLogger(__name__)

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"


def generate_chat_agent(
    collection: PostmanCollectionData,
    output_dir: str | Path,
    llm_model: str = "qwen2.5-coder:7b",
    llm_base_url: str = "http://localhost:11434",
):
    """Generate the chat agent files from templates."""
    output_dir = Path(output_dir)
    agent_dir = output_dir / "chat_agent"
    agent_dir.mkdir(parents=True, exist_ok=True)

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    for name, func in get_jinja2_filters().items():
        env.filters[name] = func

    ctx = {
        "collection_name": collection.name,
        "llm_model": llm_model,
        "llm_base_url": llm_base_url,
        "mcp_transport": "stdio",
    }

    template = env.get_template("chat_agent.py.j2")
    content = template.render(**ctx)

    agent_path = agent_dir / "agent.py"
    agent_path.write_text(content, encoding="utf-8")
    logger.info("Generated %s", agent_path)

    init_path = agent_dir / "__init__.py"
    init_path.write_text("", encoding="utf-8")
    logger.info("Generated %s", init_path)
