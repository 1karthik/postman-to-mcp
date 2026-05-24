# Postman Collection → Enterprise MCP + Chat Agent Generator

Convert a Postman collection into a fully runnable enterprise-grade MCP server and AI chat agent.

## Overview

```mermaid
flowchart LR
    A[Postman Collection] --> B[Parser]
    B --> C[MCP Generator]
    B --> D[Chat Agent Generator]
    C --> E[Generated MCP Server]
    D --> F[Generated Chat Agent]
    E --> G[Enterprise API]
    F --> E
    H[Validation Agent] --> C
    H --> D
```

## Features

- **Postman Parser** — Extract APIs, methods, headers, params, schemas, auth from v2.1 collections
- **MCP Tool Generator** — Auto-generate MCP tools with Pydantic input schemas per endpoint
- **Certificate Support** — PFX/P12, PEM/CRT/KEY with runtime loading, never hardcoded
- **Enterprise HTTP Client** — Centralized execution with retries, timeouts, SSL verification
- **Chat Agent** — ReAct-style agent that discovers and calls MCP tools dynamically
- **Validation Agent** — Self-healing pipeline: generate → launch → test → detect → fix → retry
- **Local LLM** — Qwen2.5-Coder via Ollama for descriptions, naming, and code refinement
- **Streamlit UI** — Upload, configure, generate, validate, and download as ZIP

## Quick Start

```bash
# Install
pip install -r requirements.txt

# Run the Streamlit UI
streamlit run generator/app.py

# Or use CLI directly
python -c "
from generator.parser.postman_parser import parse_postman_collection
from generator.generator.project_generator import generate_project
from generator.models import RuntimeConfig

parsed = parse_postman_collection('collection.json')
runtime = RuntimeConfig(base_url='https://api.example.com')
generate_project(parsed, runtime, './my-generated-project')
"
```

## Generated Output

```
generated_project/
├── mcp_server/
│   ├── server.py         # FastMCP entry point with all tools
│   ├── http_client.py    # Centralized HTTP with PFX/PEM cert support
│   └── config.py         # Pydantic Settings from .env
├── chat_agent/
│   └── agent.py          # LangChain ReAct agent
├── certs/                 # TLS certificates (never hardcoded)
├── .env                  # Runtime configuration
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Using the Generated Project

```bash
cd generated_project
pip install -r requirements.txt

# Start MCP server
python -m mcp_server.server

# In another terminal, run the chat agent
python -m chat_agent.agent "Show me all users"
```

## Configuration

| Variable | Description | Required |
|----------|-------------|----------|
| `BASE_URL` | Enterprise API base URL | Yes |
| `BEARER_TOKEN` | Bearer token | For Bearer auth |
| `API_KEY` | API key | For API key auth |
| `PFX_PATH` | Path to PFX/P12 cert | For mTLS |
| `PFX_PASSWORD` | PFX password | For encrypted PFX |
| `SSL_VERIFY` | Enable/disable SSL verification | No (default: true) |

## Architecture Principle

- **Deterministic** — parsing, schema generation, code generation via Jinja2 templates
- **LLM-only where needed** — descriptions, naming, repair suggestions, code refinement
- **No hardcoded secrets** — certs and tokens load at runtime from env/user input

## MVP Scope

| Support | Excluded (future) |
|---------|-------------------|
| GET/POST | OAuth flows |
| Bearer/API-Key auth | GraphQL |
| PFX certificates | SOAP |
| MCP generation | WebSockets |
| Chat agent generation | Multipart uploads |
| | Streaming APIs |
