import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from bundle_service import TenantOnboarding, process_onboarding


class FakeClient:
    def __init__(self):
        self.calls = []

    def merge(self, inputs):
        self.calls.append(("merge", inputs))
        return {"ok": True, "data": "merged-bundle"}

    def split(self, pdf, ranges):
        self.calls.append(("split", pdf, ranges))
        return {"ok": True, "data": ["page-1", "page-2"]}

    def publish(self, queue, payload):
        self.calls.append(("publish", queue, payload))
        return {"ok": True, "data": "message-1"}


def test_onboarding_merges_splits_and_queues_one_account_work_item():
    client = FakeClient()
    result = process_onboarding(
        client,
        TenantOnboarding("tenant-7", "account-9", ["a.pdf", "b.pdf"], "terms.pdf", ["1"]),
    )

    assert result.tenant_id == "tenant-7"
    assert [call[0] for call in client.calls] == ["merge", "split", "publish"]
    assert client.calls[-1][1] == "tenant-bundle-work"
    assert client.calls[-1][2]["account_id"] == "account-9"
