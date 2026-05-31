#!/usr/bin/env bash
set -euo pipefail

export OPENCLAW_ALLOW_INSECURE_PRIVATE_WS=1
openclaw devices approve --latest \
  --url ws://172.18.234.127:18789 \
  --token oc_g14_wsl_3sK8r9M2qL7xP1vT6nH4bC0yD5fJ8wR
