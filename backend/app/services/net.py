"""HTTPS helpers that work on plain macOS/Windows Python installs too.

Bundled Pythons sometimes ship without a CA bundle, which surfaces as
``SSL: CERTIFICATE_VERIFY_FAILED`` while downloading model weights. Prefer
the ``certifi`` bundle when present and then the system trust store. Never
silently disable certificate verification for model or media downloads.
"""
from __future__ import annotations

import os
import ssl
import urllib.request
from typing import Any


def configure_ca_bundle() -> None:
    """Point requests/httpx-style libraries at a usable CA bundle early."""
    try:
        import certifi  # type: ignore

        bundle = certifi.where()
        os.environ.setdefault("REQUESTS_CA_BUNDLE", bundle)
        os.environ.setdefault("CURL_CA_BUNDLE", bundle)
        os.environ.setdefault("SSL_CERT_FILE", bundle)
    except Exception:
        pass


def ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        try:
            return ssl.create_default_context()
        except Exception as exc:
            raise RuntimeError(
                "No trusted CA certificate store is available. Install certifi or repair the system certificates; "
                "AI Clipper Pro will not download models or media over an unverified connection."
            ) from exc


def urlopen(target: urllib.request.Request | str, timeout: float = 60, **kwargs: Any):
    return urllib.request.urlopen(target, timeout=timeout, context=ssl_context(), **kwargs)
