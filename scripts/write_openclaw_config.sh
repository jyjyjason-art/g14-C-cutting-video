#!/usr/bin/env bash
set -euo pipefail

install -d -m 0700 /root/.openclaw
cat >/root/.openclaw/openclaw.json <<'EOF'
{
  "gateway": {
    "mode": "local",
    "bind": "loopback",
    "auth": {
      "mode": "token",
      "token": "oc_g14_wsl_3sK8r9M2qL7xP1vT6nH4bC0yD5fJ8wR"
    },
    "controlUi": {
      "allowedOrigins": [
        "http://localhost:18789",
        "http://127.0.0.1:18789"
      ]
    }
  }
}
EOF
chmod 600 /root/.openclaw/openclaw.json
