import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class SSLCheckResult:
    def __init__(self, ok: bool, message: str, suggestion: Optional[str] = None):
        self.ok = ok
        self.message = message
        self.suggestion = suggestion


def check_pfx_certificate(
    path: Optional[str],
    password: Optional[str],
) -> SSLCheckResult:
    """Validate a PFX/P12 certificate file."""
    if not path:
        return SSLCheckResult(ok=True, message="No PFX certificate configured")

    pfx = Path(path)
    if not pfx.exists():
        return SSLCheckResult(
            ok=False,
            message=f"PFX certificate not found: {path}",
            suggestion="Verify the PFX file path. The file should be accessible from the server.",
        )

    if pfx.stat().st_size == 0:
        return SSLCheckResult(
            ok=False,
            message=f"PFX certificate is empty: {path}",
            suggestion="The certificate file exists but is empty. Re-export the certificate.",
        )

    return SSLCheckResult(ok=True, message="PFX certificate file validated")


def check_ca_bundle(path: Optional[str]) -> SSLCheckResult:
    """Validate a CA bundle file."""
    if not path:
        return SSLCheckResult(ok=True, message="No CA bundle configured")

    bundle = Path(path)
    if not bundle.exists():
        return SSLCheckResult(
            ok=False,
            message=f"CA bundle not found: {path}",
            suggestion="Verify the CA bundle file path.",
        )

    return SSLCheckResult(ok=True, message="CA bundle validated")


def check_base_url(url: Optional[str]) -> SSLCheckResult:
    """Validate the base URL format."""
    if not url:
        return SSLCheckResult(
            ok=False,
            message="No base URL configured",
            suggestion="Provide a base URL for the API (e.g., https://api.example.com).",
        )

    if not url.startswith(("http://", "https://")):
        return SSLCheckResult(
            ok=False,
            message=f"Invalid base URL scheme: {url}",
            suggestion="Base URL must start with http:// or https://.",
        )

    return SSLCheckResult(ok=True, message=f"Base URL valid: {url}")


def diagnose_ssl_error(error_message: str) -> SSLCheckResult:
    """Diagnose an SSL error and suggest a fix."""
    error_lower = error_message.lower()

    if "certificate verify failed" in error_lower:
        return SSLCheckResult(
            ok=False,
            message="SSL certificate verification failed",
            suggestion="Try setting SSL_VERIFY=false if this is an internal/dev server, "
            "or provide a valid CA_BUNDLE_PATH.",
        )
    if "pkcs12" in error_lower or "pfx" in error_lower or "p12" in error_lower:
        return SSLCheckResult(
            ok=False,
            message="PFX certificate loading failed",
            suggestion="Check that PFX_PATH points to a valid .pfx/.p12 file and "
            "PFX_PASSWORD is correct.",
        )
    if "wrong password" in error_lower or "bad decrypt" in error_lower:
        return SSLCheckResult(
            ok=False,
            message="Certificate password incorrect",
            suggestion="Verify the PFX password. It may contain special characters "
            "that need escaping.",
        )
    if "connection refused" in error_lower or "connection error" in error_lower:
        return SSLCheckResult(
            ok=False,
            message="Connection refused",
            suggestion="Verify the BASE_URL is correct and the server is reachable.",
        )
    if "timed out" in error_lower or "timeout" in error_lower:
        return SSLCheckResult(
            ok=False,
            message="Connection timed out",
            suggestion="Increase TIMEOUT in configuration, or check network connectivity.",
        )
    if "permission denied" in error_lower:
        return SSLCheckResult(
            ok=False,
            message="Permission denied accessing certificate",
            suggestion="Ensure the application has read permissions for the certificate file.",
        )

    return SSLCheckResult(
        ok=False,
        message=f"Unrecognized SSL/connection error: {error_message[:200]}",
        suggestion="Check certificate configuration and network connectivity.",
    )
