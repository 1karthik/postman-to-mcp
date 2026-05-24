import asyncio
import json
import logging
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


class MCPTester:
    """Connects to a generated MCP server and tests endpoints."""

    def __init__(self, project_dir: str | Path, timeout: int = 30):
        self.project_dir = Path(project_dir)
        self.server_script = self.project_dir / "mcp_server" / "server.py"
        self.timeout = timeout
        self.process: Optional[subprocess.Popen] = None
        self.tools: list[dict] = []

    def start_server(self) -> bool:
        """Launch the MCP server as a subprocess."""
        if not self.server_script.exists():
            logger.error("Server script not found: %s", self.server_script)
            return False

        try:
            self.process = subprocess.Popen(
                [sys.executable, str(self.server_script)],
                cwd=str(self.project_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            time.sleep(2)
            if self.process.poll() is not None:
                stderr = self.process.stderr.read() if self.process.stderr else ""
                logger.error("Server exited immediately: %s", stderr[:500])
                return False
            logger.info("MCP server started (PID: %d)", self.process.pid)
            return True
        except Exception as e:
            logger.error("Failed to start server: %s", e)
            return False

    def stop_server(self):
        """Stop the MCP server process."""
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            logger.info("MCP server stopped")

    async def test_tool(self, tool_name: str, arguments: dict) -> dict:
        """Test a single MCP tool by calling it via the client."""
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client

            server_params = StdioServerParameters(
                command=sys.executable,
                args=[str(self.server_script)],
                cwd=str(self.project_dir),
            )

            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments)
                    return {"ok": True, "tool": tool_name, "result": str(result.content)}
        except Exception as e:
            return {"ok": False, "tool": tool_name, "error": str(e)}

    async def discover_tools(self) -> list[dict]:
        """Discover all tools from the MCP server."""
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client

            server_params = StdioServerParameters(
                command=sys.executable,
                args=[str(self.server_script)],
                cwd=str(self.project_dir),
            )

            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    response = await session.list_tools()
                    self.tools = []
                    for tool in response.tools:
                        self.tools.append({
                            "name": tool.name,
                            "description": tool.description,
                            "input_schema": tool.inputSchema if hasattr(tool, 'inputSchema') else {},
                        })
                    return self.tools
        except Exception as e:
            logger.error("Failed to discover tools: %s", e)
            return []

    async def run_all_tests(self) -> list[dict]:
        """Discover tools and test each with default arguments."""
        results = []

        if not self.start_server():
            return [{"ok": False, "test": "startup", "error": "Failed to start MCP server"}]

        try:
            tools = await self.discover_tools()
            if not tools:
                results.append({"ok": False, "test": "discovery", "error": "No tools discovered"})
                return results

            results.append({"ok": True, "test": "discovery", "tools_found": len(tools)})

            for tool in tools:
                sample_args = self._build_sample_arguments(tool.get("input_schema", {}))
                test_result = await self.test_tool(tool["name"], sample_args)
                results.append(test_result)

        finally:
            self.stop_server()

        return results

    def _build_sample_arguments(self, input_schema: dict) -> dict:
        """Build sample arguments from an input schema."""
        args = {}
        properties = input_schema.get("properties", {})
        for name, prop in properties.items():
            prop_type = prop.get("type", "string")
            if prop_type == "string":
                args[name] = "test"
            elif prop_type == "integer":
                args[name] = 1
            elif prop_type == "number":
                args[name] = 1.0
            elif prop_type == "boolean":
                args[name] = False
            elif prop_type == "array":
                args[name] = []
            elif prop_type == "object":
                args[name] = {}
        return args
