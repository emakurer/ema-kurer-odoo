"""HTTP client for the EMA Kurer customer API.

Live endpoints, matching Shopify, WooCommerce and ``docs/api/carrier-integration.md``:

* ``GET  /api/v1/health``
* ``POST /api/v1/parcels``
* ``GET  /api/v1/parcels/{trackingNumber}``
* ``GET  /api/v1/parcels/{trackingNumber}/label.pdf``
* ``GET  /api/v1/parcels/{trackingNumber}/label.zpl``
* ``POST /api/v1/parcels/{trackingNumber}/cancel``

Authenticate with ``X-EMA-API-Key``. The key is never written into exception text.
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Optional

DEFAULT_EMA_BASE_URL = "https://api.emakurer.dk"
DEFAULT_TIMEOUT_SECONDS = 20
USER_AGENT = "EMA-Kurer-Odoo/1.0"

UrlOpen = Callable[..., Any]


class EmaApiError(Exception):
    """Safe API failure. ``message`` never contains the merchant API key."""

    def __init__(self, message: str, status: int = 0, code: str = ""):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code


def ema_base_url(raw: object) -> str:
    trimmed = str(raw or "").strip().rstrip("/")
    base = trimmed if trimmed else DEFAULT_EMA_BASE_URL
    if base.endswith("/api/v1"):
        base = base[: -len("/api/v1")]
    return base.rstrip("/") or DEFAULT_EMA_BASE_URL


def redact_secret(text: object, secret: object) -> str:
    value = "" if text is None else str(text)
    key = str(secret or "")
    if key:
        value = value.replace(key, "***")
    return value


class EmaApiClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_EMA_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
        urlopen: Optional[UrlOpen] = None,
    ):
        self._api_key = (api_key or "").strip()
        self.base_url = ema_base_url(base_url)
        self.timeout = timeout
        self._urlopen = urlopen or urllib.request.urlopen

    def health(self) -> dict[str, Any]:
        result = self._request("GET", "/health")
        payload = result["json"] if isinstance(result["json"], dict) else {}
        if not result["ok"]:
            raise EmaApiError(self._error_message(result), result["status"], _code(payload))
        return {
            "ok": True,
            "status": result["status"],
            "test": payload.get("test") is True,
            "version": payload.get("version") or "",
            "feature": payload.get("feature") or "",
        }

    def create_shipment(self, body: dict[str, Any]) -> dict[str, Any]:
        result = self._request("POST", "/parcels", body)
        payload = result["json"] if isinstance(result["json"], dict) else {}
        parcel = payload.get("parcel") if isinstance(payload.get("parcel"), dict) else None
        tracking = ""
        if parcel and isinstance(parcel.get("trackingNumber"), str):
            tracking = parcel["trackingNumber"].strip()
        if result["ok"] and tracking:
            return {
                "ok": True,
                "status": result["status"],
                "duplicate": payload.get("duplicate") is True,
                "parcel": parcel,
                "warning": payload.get("warning"),
            }
        raise EmaApiError(self._error_message(result), result["status"], _code(payload))

    def get_parcel(self, tracking_number: str) -> dict[str, Any]:
        path = f"/parcels/{urllib.parse.quote(tracking_number, safe='')}"
        result = self._request("GET", path)
        payload = result["json"] if isinstance(result["json"], dict) else {}
        if result["ok"] and payload.get("trackingNumber"):
            return payload
        raise EmaApiError(self._error_message(result), result["status"], _code(payload))

    def label(self, tracking_number: str, label_format: str = "pdf") -> dict[str, Any]:
        fmt = "zpl" if label_format == "zpl" else "pdf"
        path = f"/parcels/{urllib.parse.quote(tracking_number, safe='')}/label.{fmt}"
        result = self._request("GET", path, expect_json=False)
        if result["ok"] and result["raw"]:
            return {
                "ok": True,
                "status": result["status"],
                "body": result["raw"],
                "content_type": result["content_type"]
                or ("text/plain; charset=utf-8" if fmt == "zpl" else "application/pdf"),
            }
        raise EmaApiError(
            self._error_message(result, fallback=f"Label could not be downloaded (HTTP {result['status']})."),
            result["status"],
            _code(result["json"] if isinstance(result["json"], dict) else {}),
        )

    def cancel_shipment(self, tracking_number: str, reason: str = "") -> dict[str, Any]:
        path = f"/parcels/{urllib.parse.quote(tracking_number, safe='')}/cancel"
        body = {"reason": reason} if reason else {}
        result = self._request("POST", path, body)
        payload = result["json"] if isinstance(result["json"], dict) else {}
        if result["ok"] and payload.get("cancelled") is True:
            return payload
        raise EmaApiError(self._error_message(result), result["status"], _code(payload))

    def _request(
        self,
        method: str,
        path: str,
        body: Optional[dict[str, Any]] = None,
        expect_json: bool = True,
    ) -> dict[str, Any]:
        if not self._api_key:
            raise EmaApiError("EMA Kurer API key is missing.", 401, "MISSING_API_KEY")

        url = f"{self.base_url}/api/v1{path}"
        data = None
        headers = {
            "Accept": "application/json, application/pdf, text/plain",
            "X-EMA-API-Key": self._api_key,
            "User-Agent": USER_AGENT,
        }
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self._urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
                status = getattr(response, "status", None) or response.getcode()
                content_type = ""
                headers_obj = getattr(response, "headers", None)
                if headers_obj is not None:
                    content_type = headers_obj.get("Content-Type") or headers_obj.get("content-type") or ""
                return self._parse_response(int(status), raw, content_type, expect_json)
        except EmaApiError:
            raise
        except urllib.error.HTTPError as err:
            raw = err.read() if hasattr(err, "read") else b""
            content_type = ""
            if err.headers:
                content_type = err.headers.get("Content-Type") or ""
            parsed = self._parse_response(int(err.code), raw, content_type, expect_json=True)
            parsed["ok"] = False
            return parsed
        except urllib.error.URLError as err:
            reason = redact_secret(getattr(err, "reason", err), self._api_key)
            raise EmaApiError(f"EMA Kurer could not be reached: {reason}", 0, "NETWORK") from None
        except TimeoutError:
            raise EmaApiError("EMA Kurer timed out.", 0, "TIMEOUT") from None
        except socket.timeout:
            raise EmaApiError("EMA Kurer timed out.", 0, "TIMEOUT") from None
        except Exception as err:  # noqa: BLE001 - convert unexpected transport errors to a safe message
            raise EmaApiError(
                f"EMA Kurer request failed: {redact_secret(err, self._api_key)}",
                0,
                "NETWORK",
            ) from None

    def _parse_response(
        self,
        status: int,
        raw: bytes,
        content_type: str,
        expect_json: bool,
    ) -> dict[str, Any]:
        text = raw.decode("utf-8", errors="replace") if raw else ""
        parsed: Any = None
        looks_json = "json" in (content_type or "").lower() or (expect_json and text[:1] in "{[")
        if looks_json and text:
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                parsed = None
        ok = 200 <= status < 300
        return {
            "ok": ok,
            "status": status,
            "json": parsed if isinstance(parsed, dict) else None,
            "raw": raw or b"",
            "content_type": content_type or "",
            "error": _json_error(parsed) if isinstance(parsed, dict) else "",
        }

    def _error_message(self, result: dict[str, Any], fallback: str = "") -> str:
        status = int(result.get("status") or 0)
        api_error = redact_secret(result.get("error") or "", self._api_key)
        if status in (401, 403):
            return api_error or "EMA Kurer rejected the API key."
        if status == 404:
            return api_error or "EMA Kurer API was not found. Check the API URL and that the customer API is enabled."
        if status == 409:
            return api_error or "EMA Kurer cannot cancel this parcel."
        if status == 422:
            return api_error or "EMA Kurer refused the shipment."
        if status == 429:
            return api_error or "EMA Kurer rate limit exceeded. Try again in a minute."
        if status >= 500:
            return api_error or f"EMA Kurer is unavailable (HTTP {status})."
        if api_error:
            return api_error
        if fallback:
            return fallback
        if status:
            return f"EMA Kurer responded with HTTP {status}."
        return "EMA Kurer did not respond."


def _json_error(payload: dict[str, Any]) -> str:
    error = payload.get("error")
    return error.strip() if isinstance(error, str) else ""


def _code(payload: dict[str, Any]) -> str:
    code = payload.get("code")
    return code.strip() if isinstance(code, str) else ""
