#!/usr/bin/env bash
# 从零初始化本地开发环境（幂等，可重复执行）。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

command -v docker >/dev/null || { echo "缺少 docker：请启动 Docker Desktop"; exit 1; }
command -v uv >/dev/null || { echo "缺少 uv：brew install uv"; exit 1; }

[ -f deploy/.env ] || cp deploy/.env.example deploy/.env
[ -f backend/.env ] || cp backend/.env.example backend/.env
echo "==> 环境文件就绪（请确认 JWT_SECRET 已替换）"

echo "==> 启动 Postgres + Redis"
docker compose -f deploy/compose.yaml up -d

echo "==> 安装后端依赖"
cd backend
uv sync

echo "==> 执行数据库迁移"
uv run alembic upgrade head

echo
echo "完成。启动 API： make api"
echo "API 文档： http://127.0.0.1:8000/docs"
