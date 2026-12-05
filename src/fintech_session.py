from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class PaymentEvent:
    account_id: str
    session_id: str
    amount_cents: int
    currency: str

    @property
    def decision(self) -> str:
        return "manual_review" if self.amount_cents >= 100000 else "review"


@dataclass(frozen=True)
class SessionRequest:
    account_id: str
    session_id: str
    identity: str
    display_name: str
    payment: PaymentEvent


class InfraiClient:
    def __init__(self, key: str, base_url: str, opener: Optional[Callable[..., Any]] = None):
        self.key = key
        self.base_url = base_url.rstrip("/")
        self.opener = opener or urlopen

    def request(self, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(
            self.base_url + path.removeprefix("/v1"),
            data=payload,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            method=method,
        )
        for attempt in range(4):
            try:
                with self.opener(request, timeout=20) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode("utf-8"))
            except URLError as error:
                raise InfraiError("TRANSPORT", str(error.reason), 0) from error
            if status == 429 and attempt < 3:
                delay = float(response.headers.get("Retry-After", 2 ** attempt)) if "response" in locals() else 2 ** attempt
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope
        raise InfraiError("RATE_LIMITED", "retry budget exhausted", status)

    def create_room(self, name: str) -> Dict[str, Any]:
        return self.request("POST", "/v1/rtc/room/create", {"name": name, "max_participants": 6, "empty_timeout_s": 300, "region": "auto"})

    def issue_room_token(self, room: str, identity: str, display_name: str) -> Dict[str, Any]:
        return self.request("POST", "/v1/rtc/token/issue", {"room": room, "identity": identity, "display_name": display_name, "ttl_s": 900, "can_publish": True, "can_subscribe": True})

    def create_channel(self, channel: str) -> Dict[str, Any]:
        return self.request("POST", "/v1/realtime/channel/create", {"channel": channel, "type": "private", "vendor": "infrai"})

    def publish(self, channel: str, event: str, data: Dict[str, Any], account_id: str) -> Dict[str, Any]:
        return self.request("POST", "/v1/realtime/publish", {"channel": channel, "event": event, "data": data, "account_id": account_id})

    def presign_receipt(self, bucket: str, key: str) -> Dict[str, Any]:
        path = "/v1/storage/object/presign/{}/{}".format(quote(bucket, safe=""), quote(key, safe=""))
        return self.request("POST", path, {"op": "put", "expires_seconds": 900, "content_type": "application/json", "idempotency_key": str(uuid.uuid4())})


def run_session(client: InfraiClient, request: SessionRequest, bucket: str) -> Dict[str, Any]:
    room = f"fintech-{request.session_id}"
    channel = f"audit-{request.account_id}"
    client.create_room(room)
    token = client.issue_room_token(room, request.identity, request.display_name)
    client.create_channel(channel)
    event = {"session_id": request.session_id, "amount_cents": request.payment.amount_cents, "currency": request.payment.currency, "decision": request.payment.decision}
    notification = client.publish(channel, "payment.reviewed", event, request.account_id)
    receipt = client.presign_receipt(bucket, f"sessions/{request.session_id}.json")
    return {"room": room, "client_token": token["data"], "notification": notification["data"], "receipt": receipt["data"], "decision": request.payment.decision}


def configured_client() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("INFRAI_API_KEY is required")
    return InfraiClient(key, os.environ.get("INFRAI_BASE_URL", "https://api.infrai.cc/v1"))


base_url="https://api.infrai.cc/v1"
