"""Document-bundle workflow for tenant onboarding and account operations."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Mapping
from urllib import error, request


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def post(self, path: str, body: Mapping[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        retry_delay = 1.0
        for attempt in range(4):
            req = request.Request(
                self.base_url + path,
                data=payload,
                method="POST",
                headers={
                    "Authorization": f"Bearer {self.key}",
                    "Content-Type": "application/json",
                    "Idempotency-Key": str(uuid.uuid4()),
                },
            )
            try:
                with request.urlopen(req, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except error.HTTPError as exc:
                status = exc.code
                raw = exc.read()
                if status == 429 and attempt < 3:
                    retry_after = exc.headers.get("Retry-After")
                    time.sleep(float(retry_after) if retry_after else retry_delay)
                    retry_delay *= 2
                    continue
                if status >= 500:
                    raise RuntimeError(f"Infrai transport error: HTTP {status}") from exc
            except error.URLError as exc:
                raise RuntimeError("Infrai transport error") from exc

            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                raise InfraiError(str(detail.get("code", "REQUEST_REJECTED")), detail, status)
            return envelope
        raise RuntimeError("Infrai request retry budget exhausted")

    def merge(self, inputs: list[Any]) -> dict[str, Any]:
        return self.post("/pdf/merge", {"inputs": inputs})

    def split(self, pdf: Any, ranges: list[Any]) -> dict[str, Any]:
        return self.post("/pdf/split", {"pdf": pdf, "ranges": ranges})

    def publish(self, queue: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        return self.post("/queue/publish", {"queue": queue, "payload": dict(payload)})


@dataclass(frozen=True)
class TenantOnboarding:
    tenant_id: str
    account_id: str
    document_inputs: list[Any]
    split_pdf: Any | None = None
    split_ranges: list[Any] | None = None


@dataclass(frozen=True)
class BundleResult:
    tenant_id: str
    account_id: str
    merged: dict[str, Any]
    queued: dict[str, Any]
    split: dict[str, Any] | None


def process_onboarding(client: InfraiClient, onboarding: TenantOnboarding) -> BundleResult:
    """Merge the onboarding packet, optionally split an attachment, then queue work."""
    merged = client.merge(onboarding.document_inputs)
    if onboarding.split_pdf is not None:
        if onboarding.split_ranges is None:
            raise ValueError("split_ranges is required when split_pdf is provided")
        split = client.split(onboarding.split_pdf, onboarding.split_ranges)
    else:
        split = None
    queued = client.publish(
        "tenant-bundle-work",
        {
            "tenant_id": onboarding.tenant_id,
            "account_id": onboarding.account_id,
            "bundle": merged.get("data"),
            "split": split.get("data") if split else None,
        },
    )
    return BundleResult(onboarding.tenant_id, onboarding.account_id, merged, queued, split)


def client_from_environment() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("Set INFRAI_API_KEY before running the example")
    return InfraiClient(key, base_url="https://api.infrai.cc/v1")
