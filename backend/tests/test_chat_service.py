from app.integrations.dify import DifyClient
from app.services.chat_service import clean_answer


def test_clean_answer_strips_think_block() -> None:
    raw = "<think>先分析用户意图</think><!--dify-deepseek-reasoning-->请先检查 VPN 客户端。"
    assert clean_answer(raw) == "请先检查 VPN 客户端。"


def test_clean_answer_keeps_plain_text() -> None:
    assert clean_answer("  正常回答  ") == "正常回答"


def test_extract_sources_from_metadata() -> None:
    metadata = {
        "retriever_resources": [
            {
                "document_name": "01-vpn.md",
                "dataset_name": "it-helpdesk-kb",
                "content": "macOS 安装 Corp VPN 后输入服务器地址",
                "score": 0.82,
            }
        ]
    }
    sources = DifyClient._extract_sources(metadata)
    assert len(sources) == 1
    assert sources[0]["title"] == "01-vpn.md"
    assert sources[0]["score"] == 0.82
    assert sources[0]["snippet"].startswith("macOS")


def test_extract_sources_empty() -> None:
    assert DifyClient._extract_sources({}) == []


def test_decorate_answer_turns_ticket_json_into_card() -> None:
    from app.services.chat_service import decorate_answer

    raw = '{"ticket_no":"IT-20261204-ABCDEF","title":"申请安装 Notion","status":"open"}'
    text, actions = decorate_answer(raw)
    assert "IT-20261204-ABCDEF" in text
    assert actions[0]["type"] == "ticket_created"
    assert actions[0]["ticket_no"] == "IT-20261204-ABCDEF"


def test_decorate_answer_keeps_plain_text() -> None:
    from app.services.chat_service import decorate_answer

    text, actions = decorate_answer("请先检查 VPN 客户端。")
    assert text == "请先检查 VPN 客户端。"
    assert actions == []
