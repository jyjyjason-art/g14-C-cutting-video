#!/usr/bin/env python3
import json
import secrets
import time
from pathlib import Path


pending_path = Path("/root/.openclaw/devices/pending.json")
paired_path = Path("/root/.openclaw/devices/paired.json")

pending = json.loads(pending_path.read_text(encoding="utf-8"))
paired = json.loads(paired_path.read_text(encoding="utf-8"))

if not pending:
    raise SystemExit("No pending devices to approve.")

request_id, req = next(iter(pending.items()))
now = int(time.time() * 1000)
scopes = [
    "operator.admin",
    "operator.read",
    "operator.write",
    "operator.approvals",
    "operator.pairing",
]
token = secrets.token_urlsafe(32)

paired[req["deviceId"]] = {
    "deviceId": req["deviceId"],
    "publicKey": req["publicKey"],
    "platform": req["platform"],
    "clientId": req["clientId"],
    "clientMode": req["clientMode"],
    "role": req["role"],
    "roles": req["roles"],
    "scopes": scopes,
    "approvedScopes": scopes,
    "tokens": {
        req["role"]: {
            "token": token,
            "role": req["role"],
            "scopes": scopes,
            "createdAtMs": now,
        }
    },
    "createdAtMs": req["ts"],
    "approvedAtMs": now,
}

del pending[request_id]

paired_path.write_text(json.dumps(paired, indent=2) + "\n", encoding="utf-8")
pending_path.write_text(json.dumps(pending, indent=2) + "\n", encoding="utf-8")

print(json.dumps({
    "approved_request_id": request_id,
    "approved_device_id": req["deviceId"],
    "issued_token": token,
}, ensure_ascii=False))
