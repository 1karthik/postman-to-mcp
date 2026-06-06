#!/usr/bin/env python3
"""Postman → MCP + Chat Agent Generator — Streamlit Web UI."""

import json
import logging
import os
import sys
import tempfile
import zipfile
from pathlib import Path

# Ensure project root is on sys.path for imports
_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import streamlit as st

from generator.models import PostmanCollectionData, RuntimeConfig
from generator.parser.postman_parser import parse_postman_collection
from generator.generator.project_generator import generate_project
from generator.validation.validator import ValidationAgent
from generator.utils.file_utils import create_zip, ensure_dir, remove_dir

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="Postman → MCP Generator",
    page_icon="⚡",
    layout="wide",
)

TEMP_DIR = Path(tempfile.gettempdir()) / "postman-mcp-generator"


def init_session_state():
    if "parsed" not in st.session_state:
        st.session_state.parsed = None
    if "generated" not in st.session_state:
        st.session_state.generated = False
    if "generated_path" not in st.session_state:
        st.session_state.generated_path = None
    if "validation_result" not in st.session_state:
        st.session_state.validation_result = None
    if "collection_raw" not in st.session_state:
        st.session_state.collection_raw = None


def sidebar_upload():
    with st.sidebar:
        st.header("1. Upload Collection")
        collection_file = st.file_uploader(
            "Postman Collection (v2.1 JSON)",
            type=["json"],
            key="collection_upload",
        )
        env_file = st.file_uploader(
            "Postman Environment (optional)",
            type=["json"],
            key="env_upload",
        )

        st.divider()
        st.header("2. Description Enhancement")
        st.caption("Tool descriptions are always generated. Optionally enhance with AI.")

        use_ollama = st.toggle("Enhance with Ollama (Qwen2.5)", value=False)
        llm_model = st.text_input(
            "Ollama model", value="qwen2.5-coder:7b", disabled=not use_ollama
        )
        llm_url = st.text_input(
            "Ollama URL", value="http://localhost:11434", disabled=not use_ollama
        )

        use_openai = st.toggle("Enhance with OpenAI", value=False)
        openai_key = st.text_input(
            "OpenAI API Key", type="password", disabled=not use_openai
        )
        openai_model = st.text_input(
            "OpenAI model", value="gpt-4o-mini", disabled=not use_openai
        )

        st.divider()
        st.header("3. Validation")
        run_validation = st.toggle("Run validation after generation", value=True)

        return (
            collection_file, env_file,
            use_ollama, llm_model, llm_url,
            use_openai, openai_key, openai_model,
            run_validation,
        )


def render_config_form(parsed: PostmanCollectionData):
    st.header("Runtime Configuration")

    col1, col2 = st.columns(2)

    with col1:
        base_url = st.text_input(
            "Base URL",
            value=parsed.base_url or "",
            placeholder="https://api.example.com",
            help="Override the base URL from the Postman collection",
        )

        st.subheader("Authentication")
        auth_type = "none"
        if parsed.auth:
            auth_type = parsed.auth.type

        if auth_type == "bearer":
            bearer_token = st.text_input(
                "Bearer Token",
                type="password",
                help="Token for Bearer authentication",
            )
        else:
            bearer_token = None

        if auth_type == "apikey":
            api_key = st.text_input(
                "API Key",
                type="password",
                help="Key for API Key authentication",
            )
        else:
            api_key = None

        if auth_type not in ("bearer", "apikey"):
            api_key = st.text_input(
                "API Key (optional)",
                type="password",
                placeholder="Override authentication",
            )
            bearer_token = st.text_input(
                "Bearer Token (optional)",
                type="password",
                placeholder="Override authentication",
            )

    with col2:
        st.subheader("TLS / mTLS Certificates")
        pfx_file = st.file_uploader(
            "PFX/P12 Certificate (optional)",
            type=["pfx", "p12"],
            help="Enterprise TLS client certificate",
        )
        pfx_password = st.text_input(
            "PFX Password", type="password", help="Password for the PFX certificate"
        )
        ca_bundle = st.file_uploader(
            "CA Bundle (optional)", type=["pem", "crt", "cer"]
        )
        ssl_verify = st.checkbox("Verify SSL certificates", value=True)

        st.subheader("Connection")
        timeout = st.number_input("Timeout (seconds)", min_value=5, value=30)
        retries = st.number_input("Retry count", min_value=0, value=3)

    return {
        "base_url": base_url,
        "bearer_token": bearer_token,
        "api_key": api_key,
        "pfx_file": pfx_file,
        "pfx_password": pfx_password,
        "ca_bundle": ca_bundle,
        "ssl_verify": ssl_verify,
        "timeout": timeout,
        "retries": retries,
    }


def save_uploaded_files(config: dict, output_dir: Path) -> RuntimeConfig:
    """Save uploaded cert files and build a RuntimeConfig."""
    pfx_path = None
    ca_bundle_path = None

    if config.get("pfx_file"):
        certs_dir = ensure_dir(output_dir / "certs")
        pfx_dest = certs_dir / config["pfx_file"].name
        pfx_dest.write_bytes(config["pfx_file"].getvalue())
        pfx_path = str(pfx_dest)

    if config.get("ca_bundle"):
        certs_dir = ensure_dir(output_dir / "certs")
        ca_dest = certs_dir / config["ca_bundle"].name
        ca_dest.write_bytes(config["ca_bundle"].getvalue())
        ca_bundle_path = str(ca_dest)

    return RuntimeConfig(
        base_url=config.get("base_url", ""),
        pfx_path=pfx_path,
        pfx_password=config.get("pfx_password", ""),
        ca_bundle_path=ca_bundle_path,
        ssl_verify=config.get("ssl_verify", True),
        timeout=config.get("timeout", 30),
        retry_count=config.get("retries", 3),
        api_key=config.get("api_key"),
        bearer_token=config.get("bearer_token"),
    )


def run_generation(
    parsed: PostmanCollectionData,
    runtime: RuntimeConfig,
    output_dir: Path,
    use_ollama: bool = False,
    llm_model: str = "qwen2.5-coder:7b",
    llm_url: str = "http://localhost:11434",
    use_openai: bool = False,
    openai_key: str = "",
    openai_model: str = "gpt-4o-mini",
):
    """Run project generation with always-on deterministic descriptions + optional LLM."""
    from generator.utils.description_generator import (
        generate_descriptions_for_collection,
    )

    llm_descriptions = None

    if use_openai and openai_key:
        with st.spinner(f"Enhancing descriptions with OpenAI ({openai_model})..."):
            try:
                llm_descriptions = generate_descriptions_for_collection(
                    parsed.endpoints,
                    use_openai=True,
                    openai_api_key=openai_key,
                    openai_model=openai_model,
                )
                if llm_descriptions:
                    st.success(f"Enhanced {len(llm_descriptions)} descriptions with OpenAI")
            except Exception as e:
                st.warning(f"OpenAI description enhancement failed: {e}")

    elif use_ollama:
        with st.spinner(f"Enhancing descriptions with Ollama ({llm_model})..."):
            try:
                llm_descriptions = generate_descriptions_for_collection(
                    parsed.endpoints,
                    use_ollama=True,
                    ollama_model=llm_model,
                    ollama_base_url=llm_url,
                )
                if llm_descriptions:
                    st.success(f"Enhanced {len(llm_descriptions)} descriptions with Ollama")
            except Exception as e:
                st.warning(f"Ollama description enhancement failed: {e}")

    with st.spinner("Generating MCP Server & Chat Agent..."):
        gen_path = generate_project(
            collection=parsed,
            runtime=runtime,
            output_dir=output_dir,
            llm_descriptions=llm_descriptions,
            llm_model=llm_model,
            llm_base_url=llm_url,
            copy_certs=False,
        )
        st.session_state.generated = True
        st.session_state.generated_path = gen_path
        return gen_path


import asyncio


def run_validation_flow(parsed, runtime, output_dir):
    """Run validation with progress display."""
    with st.spinner("Running validation (generate → launch → test → detect → fix → retry)..."):
        agent = ValidationAgent(
            collection=parsed,
            runtime=runtime,
            output_dir=output_dir,
            max_retries=2,
        )
        result = asyncio.run(agent.run())
        st.session_state.validation_result = result
        return result


def display_validation_result(result):
    if result.passed:
        st.success("✅ All validation checks passed!")
    else:
        st.error("❌ Validation found issues")

    if result.issues:
        st.subheader("Issues Detected")
        for issue in result.issues:
            st.write(f"- {issue}")

    if result.fixes:
        st.subheader("Fixes Applied / Suggested")
        for fix in result.fixes:
            st.info(fix)


def download_zip(output_dir: Path):
    """Create a ZIP of the generated project and offer download."""
    zip_path = TEMP_DIR / "generated_project.zip"
    create_zip(output_dir, zip_path)

    with open(zip_path, "rb") as f:
        st.download_button(
            label="📦 Download Generated Project (ZIP)",
            data=f,
            file_name="mcp-generated-project.zip",
            mime="application/zip",
            use_container_width=True,
        )


def main():
    st.title("⚡ Postman Collection → Enterprise MCP + Chat Agent")
    st.markdown(
        "Upload a Postman collection and generate a fully runnable MCP server "
        "with an AI chat agent."
    )

    init_session_state()
    (
        collection_file, env_file,
        use_ollama, llm_model, llm_url,
        use_openai, openai_key, openai_model,
        run_val,
    ) = sidebar_upload()

    if not collection_file:
        st.info(
            "👈 Upload a Postman v2.1 collection JSON file to get started."
        )
        st.markdown("""
        ### How it works
        1. **Upload** your Postman collection (.json)
        2. **Configure** runtime settings (base URL, certs, auth)
        3. **Generate** an MCP server + chat agent
        4. **Validate** with automatic self-healing
        5. **Download** the ready-to-run project

        ### Support
        - GET/POST APIs
        - Bearer token & API key auth
        - PFX/P12 client certificates
        - mTLS enterprise APIs
        """)
        return

    # Parse collection
    with st.spinner("Parsing Postman collection..."):
        try:
            raw_bytes = collection_file.getvalue()
            st.session_state.collection_raw = raw_bytes

            with tempfile.NamedTemporaryFile(
                suffix=".json", delete=False
            ) as tmp:
                tmp.write(raw_bytes)
                tmp_path = tmp.name

            parsed = parse_postman_collection(tmp_path)
            os.unlink(tmp_path)

            st.session_state.parsed = parsed
            st.success(
                f"Parsed **{parsed.name}** — {len(parsed.endpoints)} endpoint(s) found"
            )
        except Exception as e:
            st.error(f"Failed to parse collection: {e}")
            return

    # Display endpoints
    with st.expander(f"📋 Discovered Endpoints ({len(parsed.endpoints)})"):
        for ep in parsed.endpoints:
            method_colors = {
                "GET": "green",
                "POST": "orange",
                "PUT": "blue",
                "DELETE": "red",
                "PATCH": "purple",
            }
            color = method_colors.get(ep.method, "gray")
            st.markdown(
                f"`{ep.method}` **{ep.path}** — {ep.name}"
            )

    st.divider()

    # Configuration form
    config = render_config_form(parsed)

    st.divider()

    # Generate button
    col1, col2 = st.columns([1, 3])
    with col1:
        generate_clicked = st.button(
            "🚀 Generate Project",
            type="primary",
            use_container_width=True,
        )

    if generate_clicked:
        output_dir = TEMP_DIR / f"project_{hash(str(parsed.name))}"
        ensure_dir(output_dir)

        runtime = save_uploaded_files(config, output_dir)

        try:
            gen_path = run_generation(
                parsed, runtime, output_dir,
                use_ollama=use_ollama,
                llm_model=llm_model,
                llm_url=llm_url,
                use_openai=use_openai,
                openai_key=openai_key,
                openai_model=openai_model,
            )

            if gen_path:
                st.success(f"✅ Project generated at `{gen_path}`")

                # Show generated structure
                with st.expander("📁 Generated Structure", expanded=True):
                    for path in sorted(gen_path.rglob("*")):
                        if path.is_file():
                            rel = path.relative_to(gen_path)
                            st.code(f"{rel}", language="text")

                # Download ZIP
                download_zip(gen_path)

                # Validation
                if run_val:
                    st.divider()
                    st.subheader("🔄 Validation Pipeline")
                    val_result = run_validation_flow(
                        parsed, runtime, output_dir
                    )
                    display_validation_result(val_result)

                # Download button in second row
                st.divider()
                download_zip(gen_path)

        except Exception as e:
            st.error(f"Generation failed: {e}")
            logger.exception("Generation error")


if __name__ == "__main__":
    main()
