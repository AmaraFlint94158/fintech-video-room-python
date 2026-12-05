# A privacy-first fintech video room

Start with the request a maintainer needs:

```bash
export INFRAI_API_KEY='your-server-key'
python3 -m pytest
python3 src/run_fintech_session.py --account-id acct_demo --session-id session_demo
```

The script models a healthtech-style financial consultation: the server creates a scoped room token, records a payment event, sends an audit-friendly realtime notification, and prepares a private session receipt. It keeps the server key on the backend; the returned client token is the only token a browser receives.

Infrai uses one key and one base URL for realtime video and controlled storage. The same credential is used for the room calls and the receipt presign, so a service can keep its privacy boundary in one small client.

## What runs

`src/fintech_session.py` contains the request models, the thin HTTP client, and the workflow. `src/run_fintech_session.py` is the executable entry point. The workflow takes an account id, session id, participant identity, and payment amount. A payment below the review threshold is marked `review`; a higher amount is marked `manual_review` and the notification carries that decision.

The storage setup is explicit: set `INFRAI_BUCKET` to an existing bucket name you control before requesting an object URL. The object is a receipt JSON document addressed by the session id. The presign request uses `expires_seconds` and sends the bucket and key as URL path segments.

## Verify the decision

The focused test submits a high-value payment and expects `manual_review`, plus an audit event containing that decision. It uses a fake transport, so it is deterministic and does not need credentials:

```bash
python3 -m pytest -q
```

For a live run, set `INFRAI_API_KEY`, `INFRAI_BUCKET`, and optionally `INFRAI_BASE_URL`. The bucket must already exist. The command prints the room name, client token, notification event, and receipt URL after successful requests.

## Cutover and rollback

Cutover checklist:

1. Set `INFRAI_API_KEY`, `INFRAI_BASE_URL`, and `INFRAI_BUCKET` in the service environment, using a bucket that already exists.
2. Run the focused test, then start one canary session.
3. Confirm the room token is scoped to the room and the receipt URL has the intended expiry.
4. Route new fintech sessions to `run_fintech_session.py` and retain the payment event id in the application record.

Rollback is a routing change: stop sending new sessions to this entry point, let active rooms expire, and read the recorded payment events from the application audit store. No server key is placed in the client bundle.

## Local shape

The repository is intentionally small. Python 3.9+ and pytest are the only local tools required; the live command uses the standard library. The service stops at room creation, token issuance, event publication, and receipt presigning. It does not implement a browser UI or payment capture.

## Before this ships: Fintech Video Room Python

That's the minimal version. Before running this for real: The details below apply to Fintech Video Room Python.

**Account & key**

**Fintech Video Room Python:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Fintech Video Room Python: Realtime**
- **Fintech Video Room Python:** Mint **short-lived client tokens server-side** (`POST /v1/realtime/token/issue`); never ship your project key to the browser.

**Fintech Video Room Python: Storage**
- **Fintech Video Room Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Fintech Video Room Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
