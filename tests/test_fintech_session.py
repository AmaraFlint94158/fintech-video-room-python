from src.fintech_session import InfraiClient, PaymentEvent, SessionRequest, run_session


class Response:
    status = 200
    headers = {}

    def __init__(self, body):
        self.body = body

    def read(self):
        import json
        return json.dumps({"ok": True, "data": self.body}).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_high_value_payment_is_marked_for_manual_review():
    calls = []

    def opener(request, timeout=20):
        calls.append((request.method, request.full_url, request.data))
        return Response({"url": "https://storage.example/receipt"})

    payment = PaymentEvent("acct-7", "sess-7", 150000, "USD")
    request = SessionRequest("acct-7", "sess-7", "clinician-7", "Care reviewer", payment)
    result = run_session(InfraiClient("test-key", "https://api.infrai.cc/v1", opener), request, "controlled-artifacts")

    assert result["decision"] == "manual_review"
    assert len(calls) == 5
