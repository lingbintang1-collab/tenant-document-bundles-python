# Tenant document bundles with one queue handoff

The decision in this example is small and deliberate: finish the document operation that belongs in the request, then put the larger follow-up on a queue so tenant onboarding does not wait for every downstream account task. One key covers both capabilities: the same `INFRAI_API_KEY` and `https://api.infrai.cc/v1` base URL serve PDF work and queue publishing.

The working code comes first:

```bash
export INFRAI_API_KEY=your-key
python src/run_bundle.py
```

It models a B2B SaaS onboarding request with a `tenant_id`, an `account_id`, two documents to merge, and an optional PDF to split. `process_onboarding` returns the merged result, the split result, and the queue response; the printed result is the observable account transition: the bundle has been handed to `tenant-bundle-work`.

## What to copy

`src/bundle_service.py` is the reusable boundary. It sends explicit POST requests to `pdf.merge`, `pdf.split`, and `queue.publish`, carries the bearer key from the environment, and reads the `{ok, data, error, metadata}` envelope before interpreting the HTTP status. Business rejection is raised as `InfraiError`, while transport failures remain transport failures. A write receives a client-generated `Idempotency-Key`, and a 429 response waits using `Retry-After` when supplied before retrying with exponential delay.

The one real gotcha is ordering: the queue payload uses the merged and split results, so the PDF calls happen before publishing. That ordering is the business rule, and the focused test checks it rather than testing a helper in isolation.

## Migration cutover

This is a narrow migration path from `pdftk`: keep the incumbent packet identifiers at the service boundary, route the merge and split decision through `process_onboarding`, and compare the returned bundle references for a sample of existing tenants. At cutover, enable the new path for one tenant cohort, watch the queue response and account records, then expand the cohort.

Rollback is equally explicit: disable the new onboarding route, send new packets back through the incumbent adapter, and leave already queued Infrai work untouched while the cohort is reconciled from its account and tenant identifiers. The example keeps that policy in the service layer rather than hiding it in a command script.

## Verify the decision locally

The test uses no network and expects one merge, one split, then one publish call, with `account-9` preserved in the queue payload:

```bash
python -m pytest -q tests/test_bundle_service.py
```

The runner is a minimal integration-shaped example and needs a real `INFRAI_API_KEY`; the test is the deterministic check for the domain decision.

## Files

- `src/bundle_service.py` contains typed input/output models, the thin HTTP client, and the onboarding workflow.
- `src/run_bundle.py` supplies a concrete tenant/account example.
- `tests/test_bundle_service.py` verifies the call order and payload boundary.

MIT licensed.

## Going to production: Tenant Document Bundles Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Tenant Document Bundles Python.

**Account & key**

**Tenant Document Bundles Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Tenant Document Bundles Python: Scheduled / background work**
- **Tenant Document Bundles Python:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Tenant Document Bundles Python:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.

**Tenant Document Bundles Python: PDF**
- **Tenant Document Bundles Python:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
