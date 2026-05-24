"""Tests for the Validation Agent."""

from generator.validation.ssl_checker import (
    check_base_url,
    check_pfx_certificate,
    diagnose_ssl_error,
)


def test_check_base_url_valid():
    result = check_base_url("https://api.example.com")
    assert result.ok is True


def test_check_base_url_missing():
    result = check_base_url(None)
    assert result.ok is False


def test_check_base_url_invalid_scheme():
    result = check_base_url("ftp://api.example.com")
    assert result.ok is False


def test_check_base_url_empty():
    result = check_base_url("")
    assert result.ok is False


def test_check_pfx_missing():
    result = check_pfx_certificate(None, None)
    assert result.ok is True  # No cert configured is not a failure


def test_check_pfx_not_found(tmp_path):
    result = check_pfx_certificate(
        str(tmp_path / "nonexistent.pfx"), "password"
    )
    assert result.ok is False


def test_diagnose_ssl_verify_failed():
    result = diagnose_ssl_error("certificate verify failed")
    assert result.ok is False
    assert "SSL_VERIFY" in (result.suggestion or "")


def test_diagnose_pfx_error():
    result = diagnose_ssl_error("pkcs12 error: bad password")
    assert result.ok is False
    assert "PFX_PASSWORD" in (result.suggestion or "")


def test_diagnose_connection_refused():
    result = diagnose_ssl_error("Connection refused")
    assert result.ok is False
    assert "BASE_URL" in (result.suggestion or "")


def test_diagnose_timeout():
    result = diagnose_ssl_error("Connection timed out")
    assert result.ok is False
    assert "TIMEOUT" in (result.suggestion or "")


def test_diagnose_wrong_password():
    result = diagnose_ssl_error("wrong password")
    assert result.ok is False
    assert "password" in (result.suggestion or "").lower()
