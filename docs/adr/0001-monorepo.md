# ADR 0001：单仓库（monorepo）承载 backend 与 mobile

- 状态：已接受
- 日期：2026-12-04

## 背景

项目包含 FastAPI 后端、Flutter 客户端、部署脚本、Dify DSL 与文档。团队只有一名开发者，
目标是可演示、可复现、可作为 FDE/面试作品展示。

前端与后端之间存在强协议耦合：聊天响应里的 `sources` / `actions` / `conversation_id`、
工单的确认流程都会在 Phase 4–5 反复调整。

## 决策

使用一个仓库，Flutter 放在 `mobile/`，与 `backend/`、`deploy/`、`dify/`、`docs/` 同级。

## 理由

1. 单人项目没有权限隔离、独立发版、跨产品复用这三个分仓的真实动机。
2. 协议变更可以一个 commit 同时改后端 schema 与 Dart 模型，保证原子性。
3. 评审者 clone 一次即可获得架构图、DSL、Compose、测试与演示脚本。
4. 先合后分容易（`git subtree split --prefix=mobile` 可保留历史），先分后合成本高。

## 后果

- 随着 `mobile/` 变大，clone 体积会增加；用 `.gitignore` 排除 `build/`、`Pods/`、`.dart_tool/`。
- CI 需要使用路径过滤，避免改 Flutter 也跑后端流水线（Phase 6 再引入）。
- 若满足以下任一条件，再拆仓库：
  - 第二个人专职移动端，需要权限边界；
  - App 上架且发版节奏与后端解耦；
  - 客户端要复用到其他后端/产品。
- 拆分时用 OpenAPI 生成的 Dart client 锁定契约，`docs/` 留在主仓。
