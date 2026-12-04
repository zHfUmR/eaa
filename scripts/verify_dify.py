#!/usr/bin/env python
"""验证 Dify 应用与知识库是否可用。

用法：
    cd backend
    .venv/bin/python ../scripts/verify_dify.py
    .venv/bin/python ../scripts/verify_dify.py "公司年假有几天"

读取 backend/.env 里的 DIFY_BASE_URL / DIFY_APP_API_KEY / DIFY_PROXY，
逐个问题调用，打印命中的知识库文档与分数。
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import httpx

THINK_RE = re.compile(r"<think>.*?</think>", re.S)
MARKER = "<!--dify-deepseek-reasoning-->"

DEFAULT_QUESTIONS = [
    "macOS 怎么连接公司 VPN？",
    "公司年假有几天？",
]


def load_env() -> dict[str, str]:
    env_path = Path(__file__).resolve().parent.parent / "backend" / ".env"
    if not env_path.exists():
        sys.exit(f"找不到 {env_path}")
    return dict(
        line.split("=", 1)
        for line in env_path.read_text().splitlines()
        if "=" in line and not line.strip().startswith("#")
    )


def main() -> None:
    # httpx 解析 NO_PROXY 里的 [::1] 会报错，这里直接移除，用显式代理。
    for key in ("NO_PROXY", "no_proxy"):
        os.environ.pop(key, None)

    env = load_env()
    base = env["DIFY_BASE_URL"].rstrip("/")
    api_key = env["DIFY_APP_API_KEY"]
    proxy = env.get("DIFY_PROXY") or os.getenv("HTTPS_PROXY") or os.getenv("https_proxy")

    if not api_key:
        sys.exit("backend/.env 里没有 DIFY_APP_API_KEY")

    questions = sys.argv[1:] or DEFAULT_QUESTIONS
    client = httpx.Client(timeout=120, proxy=proxy, trust_env=False)
    conversation_id: str | None = None

    for question in questions:
        payload: dict = {
            "inputs": {},
            "query": question,
            "response_mode": "blocking",
            "user": "verify-script",
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id

        response = client.post(
            f"{base}/v1/chat-messages",
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
        )
        print(f"\n=== {question}")
        if response.status_code != 200:
            print(f"HTTP {response.status_code}: {response.text[:300]}")
            continue

        data = response.json()
        conversation_id = data.get("conversation_id") or conversation_id
        metadata = data.get("metadata") or {}
        resources = metadata.get("retriever_resources") or []
        answer = THINK_RE.sub("", data.get("answer", "")).replace(MARKER, "").strip()

        print(f"mode={data.get('mode')}  resources={len(resources)}")
        for item in resources[:5]:
            score = item.get("score") or 0
            print(f"  - {item.get('document_name')}  score={score:.3f}")
        print(f"answer: {answer[:220]}")


if __name__ == "__main__":
    main()
