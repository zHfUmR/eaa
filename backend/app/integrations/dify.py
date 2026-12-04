from dataclasses import dataclass, field

import httpx

from app.core.config import settings


@dataclass(slots=True)
class DifyChatResult:
    answer: str
    conversation_id: str
    message_id: str
    sources: list[dict] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)


class DifyError(RuntimeError):
    """Dify 调用失败（超时、鉴权、上游错误）。由 API 层转换为可理解的降级提示。"""


class DifyClient:
    """Dify API 适配层。Flutter 永远不接触这个类，也不持有 Dify Key。

    Phase 4 才会真正接入；端点选择取决于 Dify 应用类型：
    - Chatflow / Chat App -> /v1/chat-messages
    - Workflow App        -> /v1/workflows/run
    """

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.base_url = (base_url or settings.dify_base_url).rstrip("/")
        self.api_key = api_key or settings.dify_app_api_key
        self.timeout = timeout or settings.dify_timeout_seconds

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def chat(
        self,
        query: str,
        user_id: str,
        conversation_id: str | None = None,
    ) -> DifyChatResult:
        payload = {
            "inputs": {},
            "query": query,
            "response_mode": "blocking",
            "user": user_id,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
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
        return DifyChatResult(
            answer=data.get("answer", ""),
            conversation_id=data.get("conversation_id", ""),
            message_id=data.get("message_id", ""),
        )
