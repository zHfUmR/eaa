# dify/

这个目录只放**可版本化**的 Dify 产物，不放 Dify 源码，也不放密钥。

```
dify/
├── workflows/     Workflow / Chatflow 的 DSL 导出（YAML）
└── knowledge/     脱敏后的 IT 知识库样例与 RAG 评估集
```

## 导出工作流

1. 在 Dify 控制台打开应用 → 「编排」→ 右上角「导出 DSL」。
2. 保存为 `dify/workflows/it-helpdesk-<版本>.yml`。
3. 修改 Prompt 或工具后重新导出，并在 commit message 里说明行为变化。

## 知识库样例

`knowledge/` 下已有 6 份脱敏样例文档（VPN、邮箱、密码/MFA、软件安装、网络排障、SLA）
和 12 题评估集，建库步骤见 `knowledge/README.md`。换真实文档时保持同样的
「编号 + 版本 + 生效日期 + 负责人」结构，方便版本管理。

如果需要扩充，建议 8–15 份原创或脱敏文档（Markdown/PDF/DOCX），例如：

- VPN 安装与连接指南
- 公司邮箱配置说明
- Windows/macOS 软件安装规范
- 密码重置与 MFA 常见问题
- 打印机连接排障
- 办公网络故障排查 SOP
- 软件安装申请流程
- IT 服务台 SLA 与工单优先级说明

禁止上传真实员工隐私、密码、密钥或未授权资料。

## 评估集

`knowledge/eval-set.md` 至少 30 题，覆盖：

1. 直接命中
2. 同义表达
3. 跨段落/多文档
4. 过期信息
5. 知识库无答案
6. 提示注入（文档内嵌指令）

每题记录：问题、期望答案、命中文档、实际回答、评分。

## 运行 Dify

Dify 本体在 `~/Projects/dify`：

```bash
cd ~/Projects/dify/docker
docker compose up -d
docker compose ps
```

本仓库的 `backend/.env` 只保存 `DIFY_BASE_URL` 与 `DIFY_APP_API_KEY`。
