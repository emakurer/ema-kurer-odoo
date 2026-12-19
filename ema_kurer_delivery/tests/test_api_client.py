import io
import json
import unittest
import urllib.error
from email.message import EmailMessage

from helpers import MODULE_ROOT  # noqa: F401
from lib.api_client import EmaApiClient, EmaApiError, ema_base_url, redact_secret


class FakeResponse:
    def __init__(self, status, body, content_type="application/json"):
        self.status = status
        self._body = body if isinstance(body, bytes) else body.encode("utf-8")
        self.headers = {"Content-Type": content_type}

    def read(self):
        return self._body

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeOpener:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def __call__(self, request, timeout=20):
        self.calls.append(request)
        return self.handler(request, timeout)


def http_error(status, payload):
    body = json.dumps(payload).encode("utf-8")
    headers = EmailMessage()
    headers["Content-Type"] = "application/json"
    return urllib.error.HTTPError(
        url="https://api.emakurer.dk/api/v1/health",
        code=status,
        msg="error",
        hdrs=headers,
        fp=io.BytesIO(body),
    )


class ApiClientTests(unittest.TestCase):
    def test_base_url_strips_api_suffix(self):
        self.assertEqual(ema_base_url("https://api.emakurer.dk/api/v1/"), "https://api.emakurer.dk")
        self.assertEqual(ema_base_url(""), "https://api.emakurer.dk")

    def test_health_sends_api_key_header(self):
        def handler(request, timeout):
            self.assertEqual(request.full_url, "https://api.emakurer.dk/api/v1/health")
            self.assertEqual(request.get_header("X-ema-api-key"), "ema_test_secret")
            return FakeResponse(200, json.dumps({"ok": True, "version": "v1", "test": True}))

        client = EmaApiClient("ema_test_secret", urlopen=FakeOpener(handler))
        health = client.health()
        self.assertTrue(health["ok"])
        self.assertTrue(health["test"])

    def test_create_shipment_and_label(self):
        def handler(request, timeout):
            if request.full_url.endswith("/parcels") and request.get_method() == "POST":
                body = json.loads(request.data.decode("utf-8"))
                self.assertEqual(body["serviceType"], "SAME_DAY_EVENING")
                self.assertEqual(body["source"], "api_v1")
                return FakeResponse(
                    201,
                    json.dumps(
                        {
                            "parcel": {
                                "id": "p1",
                                "trackingNumber": "EMA261208A1B2C3",
                                "status": "CREATED",
                                "trackingUrl": "https://portal.emakurer.dk/track/tok",
                            }
                        }
                    ),
                )
            if request.full_url.endswith("/label.pdf"):
                return FakeResponse(200, b"%PDF-label", "application/pdf")
            raise AssertionError(request.full_url)

        client = EmaApiClient("ema_live_secret", urlopen=FakeOpener(handler))
        created = client.create_shipment(
            {
                "orderReference": "S1",
                "recipientName": "A",
                "deliveryAddress": "Gade 1",
                "deliveryPostal": "4600",
                "serviceType": "SAME_DAY_EVENING",
                "source": "api_v1",
            }
        )
        self.assertEqual(created["parcel"]["trackingNumber"], "EMA261208A1B2C3")
        label = client.label("EMA261208A1B2C3", "pdf")
        self.assertTrue(label["body"].startswith(b"%PDF"))

    def test_cancel_and_duplicate(self):
        def handler(request, timeout):
            if request.full_url.endswith("/cancel"):
                return FakeResponse(200, json.dumps({"cancelled": True, "alreadyCancelled": False}))
            return FakeResponse(
                200,
                json.dumps({"duplicate": True, "parcel": {"id": "p1", "trackingNumber": "EMA1"}}),
            )

        client = EmaApiClient("ema_live_secret", urlopen=FakeOpener(handler))
        created = client.create_shipment({"orderReference": "S1"})
        self.assertTrue(created["duplicate"])
        cancelled = client.cancel_shipment("EMA1")
        self.assertTrue(cancelled["cancelled"])

    def test_errors_never_include_api_key(self):
        secret = "ema_live_super_secret_key"

        def handler(request, timeout):
            raise http_error(401, {"error": f"bad key {secret}", "code": "INVALID_API_KEY"})

        client = EmaApiClient(secret, urlopen=FakeOpener(handler))
        with self.assertRaises(EmaApiError) as ctx:
            client.health()
        self.assertNotIn(secret, str(ctx.exception))
        self.assertNotIn(secret, ctx.exception.message)
        self.assertEqual(ctx.exception.status, 401)

    def test_status_mapping(self):
        cases = [
            (403, "EMA Kurer rejected the API key."),
            (422, "Postnummeret er uden for EMA Kurers område på Sjælland"),
            (500, "EMA Kurer is unavailable (HTTP 500)."),
        ]
        for status, expected in cases:
            def handler(request, timeout, status=status):
                payload = {"error": expected} if status == 422 else {}
                raise http_error(status, payload)

            client = EmaApiClient("ema_live_x", urlopen=FakeOpener(handler))
            with self.assertRaises(EmaApiError) as ctx:
                client.health()
            self.assertIn(expected.split(" ")[0], ctx.exception.message)

    def test_redact_secret(self):
        self.assertEqual(redact_secret("key=abc", "abc"), "key=***")


if __name__ == "__main__":
    unittest.main()
