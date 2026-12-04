#!/usr/bin/env bash
# 启动本地 API（热重载）。
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/backend"
exec uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
