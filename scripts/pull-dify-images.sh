#!/usr/bin/env bash
# 拉取 Dify 镜像，网络不稳时自动换镜像源重试。
# 用法：
#   scripts/pull-dify-images.sh            # 只拉镜像
#   scripts/pull-dify-images.sh --up       # 拉完后启动 Dify
#
# 说明：Dify 部署在 ~/Projects/dify，本脚本只操作镜像，不修改仓库。
set -uo pipefail

DIFY_DIR="${DIFY_DIR:-$HOME/Projects/dify/docker}"
START=0
[ "${1:-}" = "--up" ] && START=1

cd "$DIFY_DIR" || { echo "找不到 $DIFY_DIR"; exit 1; }

# 空字符串表示直连 Docker Hub
MIRRORS=("docker.1ms.run" "docker.m.daocloud.io" "dockerproxy.net" "hub.rat.dev" "")
IMAGES=(
  "postgres:15-alpine"
  "redis:6-alpine"
  "langgenius/dify-api:1.20.0"
  "langgenius/dify-web:1.20.0"
  "langgenius/dify-plugin-daemon:0.6.16-local"
  "langgenius/dify-agent-backend:1.20.0"
  "langgenius/dify-agent-local-sandbox:1.20.0"
)

failed=0
for img in "${IMAGES[@]}"; do
  done_ok=0
  for mirror in "${MIRRORS[@]}"; do
    ref="${mirror:+$mirror/}$img"
    for attempt in 1 2 3; do
      echo "==> pull $ref (attempt $attempt)"
      if docker pull "$ref"; then
        if [ -n "$mirror" ]; then docker tag "$ref" "$img"; fi
        done_ok=1
        break 3
      fi
      sleep 5
    done
  done
  if [ "$done_ok" -eq 0 ]; then
    echo "!!! 拉取失败：$img"
    failed=$((failed + 1))
  fi
done

if [ "$failed" -gt 0 ]; then
  echo "有 $failed 个镜像失败，可直接重跑本脚本（已下载的层会复用）。"
  exit 1
fi

echo "镜像已就绪。"
if [ "$START" -eq 1 ]; then
  docker compose up -d
  docker compose ps --all
  echo "打开 http://localhost/install 完成初始化"
fi
