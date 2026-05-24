"""Tests for the MCP Server Generator and Project Generator."""

import json
from pathlib import Path

from generator.models import (
    ApiEndpoint,
    AuthConfig,
    PostmanCollectionData,
    RuntimeConfig,
)
from generator.generator.mcp_generator import generate_mcp_server
from generator.generator.project_generator import generate_project


SAMPLE_COLLECTION = PostmanCollectionData(
    name="Test API",
    description="A test API",
    base_url="https://api.example.com",
    endpoints=[
        ApiEndpoint(
            id="get_users",
            name="Get Users",
            method="GET",
            url="https://api.example.com/users",
            path="/users",
            query_params=[],
            description="Get a list of users",
        ),
        ApiEndpoint(
            id="create_user",
            name="Create User",
            method="POST",
            url="https://api.example.com/users",
            path="/users",
            query_params=[],
            request_body=None,
            auth=AuthConfig(type="bearer", value="Bearer test-token"),
            description="Create a new user",
        ),
    ],
    auth=AuthConfig(type="bearer"),
)

SAMPLE_RUNTIME = RuntimeConfig(
    base_url="https://api.example.com",
    bearer_token="runtime-token",
    timeout=30,
    retry_count=3,
)


def test_generate_mcp_server_files(tmp_path: Path):
    generate_mcp_server(SAMPLE_COLLECTION, SAMPLE_RUNTIME, tmp_path)

    assert (tmp_path / "mcp_server" / "server.py").exists()
    assert (tmp_path / "mcp_server" / "http_client.py").exists()
    assert (tmp_path / "mcp_server" / "config.py").exists()
    assert (tmp_path / "mcp_server" / "__init__.py").exists()


def test_generated_server_contains_tools(tmp_path: Path):
    generate_mcp_server(SAMPLE_COLLECTION, SAMPLE_RUNTIME, tmp_path)

    server_content = (
        tmp_path / "mcp_server" / "server.py"
    ).read_text()

    assert "get_users" in server_content
    assert "create_user" in server_content
    assert "FastMCP" in server_content


def test_generated_config_has_base_url(tmp_path: Path):
    generate_mcp_server(SAMPLE_COLLECTION, SAMPLE_RUNTIME, tmp_path)

    config_content = (
        tmp_path / "mcp_server" / "config.py"
    ).read_text()

    assert "base_url: str" in config_content
    assert "https://api.example.com" in config_content


def test_generated_http_client_imports(tmp_path: Path):
    generate_mcp_server(SAMPLE_COLLECTION, SAMPLE_RUNTIME, tmp_path)

    client_content = (
        tmp_path / "mcp_server" / "http_client.py"
    ).read_text()

    assert "Pkcs12Adapter" in client_content
    assert "class HttpClient" in client_content


def test_generated_env_file(tmp_path: Path):
    generate_mcp_server(SAMPLE_COLLECTION, SAMPLE_RUNTIME, tmp_path)

    env_content = (tmp_path / ".env").read_text()
    assert "BASE_URL=" in env_content
    assert "SSL_VERIFY" in env_content


def test_generated_requirements(tmp_path: Path):
    generate_mcp_server(SAMPLE_COLLECTION, SAMPLE_RUNTIME, tmp_path)

    req_content = (tmp_path / "requirements.txt").read_text()
    assert "mcp" in req_content
    assert "pydantic" in req_content
    assert "requests-pkcs12" in req_content


def test_project_generator_full_structure(tmp_path: Path):
    output_dir = tmp_path / "generated"
    generate_project(SAMPLE_COLLECTION, SAMPLE_RUNTIME, output_dir)

    assert (output_dir / "mcp_server" / "server.py").exists()
    assert (output_dir / "chat_agent" / "agent.py").exists()
    assert (output_dir / "certs").exists()
    assert (output_dir / ".env").exists()
    assert (output_dir / "requirements.txt").exists()
    assert (output_dir / "docker-compose.yml").exists()
    assert (output_dir / "README.md").exists()
    assert (output_dir / "Dockerfile").exists()


def test_project_generator_chat_agent(tmp_path: Path):
    output_dir = tmp_path / "generated"
    generate_project(SAMPLE_COLLECTION, SAMPLE_RUNTIME, output_dir)

    agent_content = (output_dir / "chat_agent" / "agent.py").read_text()
    assert "MCPClient" in agent_content
    assert "execute_direct" in agent_content
    assert "try_llm" in agent_content
    assert "format_tool_help" in agent_content
