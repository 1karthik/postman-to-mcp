import logging
from typing import Optional

logger = logging.getLogger(__name__)


class LLMClient:
    """Client for local LLM (Qwen2.5-Coder via Ollama)."""

    def __init__(
        self,
        model: str = "qwen2.5-coder:7b",
        base_url: str = "http://localhost:11434",
        enabled: bool = True,
    ):
        self.model = model
        self.base_url = base_url
        self.enabled = enabled
        self._llm = None

    def _get_llm(self):
        if self._llm is not None:
            return self._llm
        try:
            from langchain_ollama import ChatOllama
            self._llm = ChatOllama(model=self.model, base_url=self.base_url)
            return self._llm
        except ImportError:
            logger.warning("langchain-ollama not installed, LLM features disabled")
            self.enabled = False
            return None
        except Exception as e:
            logger.warning("Failed to connect to Ollama: %s", e)
            self.enabled = False
            return None

    def generate(self, prompt: str, max_tokens: int = 100) -> Optional[str]:
        """Generate text using the LLM."""
        if not self.enabled:
            return None

        llm = self._get_llm()
        if not llm:
            return None

        try:
            result = llm.invoke(prompt)
            return result.content.strip()
        except Exception as e:
            logger.warning("LLM generation failed: %s", e)
            return None

    def generate_tool_description(
        self, method: str, path: str, name: str, params: list | None = None
    ) -> Optional[str]:
        """Generate a description for an API tool."""
        from generator.llm.prompts import build_description_prompt

        prompt = build_description_prompt(method, path, name, params)
        return self.generate(prompt, max_tokens=120)

    def generate_tool_name(
        self, method: str, path: str, name: str
    ) -> Optional[str]:
        """Suggest a function name for an endpoint."""
        from generator.llm.prompts import build_name_suggestion_prompt

        prompt = build_name_suggestion_prompt(method, path, name)
        result = self.generate(prompt, max_tokens=60)
        if result:
            import re
            result = re.sub(r"[^a-zA-Z0-9_]", "", result.strip())
        return result

    def suggest_repair(self, error: str, tool_name: str, method: str, path: str) -> Optional[str]:
        """Get repair suggestion for an error."""
        from generator.llm.prompts import build_repair_prompt

        prompt = build_repair_prompt(error, tool_name, method, path)
        return self.generate(prompt, max_tokens=200)

    def refine_code(self, code: str) -> Optional[str]:
        """Refine generated code."""
        from generator.llm.prompts import build_refinement_prompt

        prompt = build_refinement_prompt(code)
        return self.generate(prompt, max_tokens=500)


def generate_descriptions(
    collection,
    llm_model: str = "qwen2.5-coder:7b",
    llm_base_url: str = "http://localhost:11434",
) -> dict[str, str]:
    """Generate LLM-enhanced descriptions for all endpoints in a collection."""
    client = LLMClient(model=llm_model, base_url=llm_base_url)
    descriptions: dict[str, str] = {}

    for endpoint in collection.endpoints:
        params = [
            {"name": qp.name, "type": "string"}
            for qp in endpoint.query_params
        ]
        desc = client.generate_tool_description(
            endpoint.method, endpoint.path, endpoint.name, params
        )
        if desc:
            descriptions[endpoint.id] = desc

        # Also try to enhance the name
        name_suggestion = client.generate_tool_name(
            endpoint.method, endpoint.path, endpoint.name
        )
        if name_suggestion and len(name_suggestion) > 2:
            endpoint.id = name_suggestion

    return descriptions
