# ADR 0003：开发期使用 Dify Cloud，交付形态保留自托管

- 状态：已接受
- 日期：2026-12-04

## 背景

Dify 自托管需要 Docker 拉取约 2GB 的核心镜像（`dify-api`、`plugin-daemon`、`weaviate` 等）。
本机网络到 Docker Hub 的链路不稳定：直连被阻断，镜像站大层频繁 `unexpected EOF`，
代理带宽在 30KB/s–3.6MB/s 之间波动。这阻塞了 Phase 2（RAG）和 Phase 4（工具闭环）。

Dify Cloud 与自托管使用同一套应用模型与 API（`/v1/chat-messages`、`/v1/workflows/run`），
DSL 可导出导入。

## 决策

1. 开发期使用 Dify Cloud（`DIFY_BASE_URL=https://api.dify.ai`）推进 Phase 2/4。
2. 代码保持部署形态无关：只通过 `DIFY_BASE_URL` + `DIFY_APP_API_KEY` 切换。
3. 自托管作为 Phase 6 的交付能力保留，不作为当前阻塞项；网络恢复后补齐镜像即可。
4. 若最终演示环境不可用 Cloud，退回自托管，知识库需重新索引。

## 后果

- Phase 2/4 不再被镜像下载阻塞。
- 交付清单里的“私有化部署”暂时只有脚本和文档，没有实物演示，面试时需如实说明。
- 知识库文档与 Workflow DSL 必须可迁移（DSL 导出、知识库文档保留在 `dify/knowledge/`）。
- 演示前需确认 Cloud 配额与网络；本地自托管仍是对断网场景更稳的备选。
