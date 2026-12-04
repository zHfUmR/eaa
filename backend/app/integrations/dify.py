import os
from dataclasses import dataclass, field

import httpx

from app.core.config import settings


@dataclass(slots=True)
class DifyChatResult:
    answer: str
    conversation_id: str
    message_id: str
    workflow_run_id: str | None = None
    sources: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)


class DifyError(RuntimeError):
    """Dify 调用失败（超时、鉴权、上游错误）。由 API 层转换为可理解的降级提示。"""


class DifyClient:
    """Dify API 适配层。Flutter 永远不接触这个类，也不持有 Dify Key。

    端点按应用类型区分：
    - Chatflow / Chat App -> /v1/chat-messages
    - Workflow App        -> /v1/workflows/run
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
        proxy: str | None = None,
    ) -> None:
        self.base_url = (base_url or settings.dify_base_url).rstrip("/")
        self.api_key = api_key or settings.dify_app_api_key
        self.timeout = timeout or settings.dify_timeout_seconds
        # 显式代理，避免 httpx 解析 NO_PROXY 里带方括号的 IPv6 地址时报错。
        self.proxy = (
            proxy
            if proxy is not None
            else (
                settings.dify_proxy or os.getenv("HTTPS_PROXY") or os.getenv("https_proxy") or None
            )
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _client(self) -> httpx.AsyncClient:
        kwargs: dict = {"timeout": self.timeout, "trust_env": False}
        if self.proxy:
            kwargs["proxy"] = self.proxy
        return httpx.AsyncClient(**kwargs)

    @staticmethod
    def _extract_sources(metadata: dict) -> list[dict]:
        sources: list[dict] = []
        for item in metadata.get("retriever_resources") or []:
            content = (item.get("content") or "").strip()
            sources.append(
                {
                    "title": item.get("document_name") or item.get("dataset_name") or "知识库",
                    "section": item.get("segment_title") or None,
                    "score": item.get("score"),
                    "snippet": content[:120] or None,
                }
            )
        return sources

    async def chat(
        self,
        query: str,
        user_id: str,
        conversation_id: str | None = None,
    ) -> DifyChatResult:
        payload: dict = {
            "inputs": {},
            "query": query,
            "response_mode": "blocking",
            "user": user_id,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id

        try:
            async with self._client() as client:
                response = await client.post(
                    f"{self.base_url}/v1/chat-messages",
                    headers=self._headers(),
                    json=payload,
                )
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise DifyError(f"Dify 返回 {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            raise DifyError("Dify 请求失败或超时") from exc

        data = response.json()
        metadata = data.get("metadata") or {}
        return DifyChatResult(
            answer=data.get("answer", ""),
            conversation_id=data.get("conversation_id", "") or "",
            message_id=data.get("message_id", ""),
            workflow_run_id=data.get("workflow_run_id") or metadata.get("workflow_run_id"),
            sources=self._extract_sources(metadata),
        )
