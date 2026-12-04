# mobile/（Phase 5）

Flutter 客户端，目标平台 **iOS + Android**，不做桌面端。

## 范围

- 登录（JWT 安全存储）
- AI 助手对话：流式输出、来源引用、工单操作卡片
- 工单列表（状态筛选）与详情（时间线）
- 个人中心

## 约束

- 所有请求走 FastAPI，不直连 Dify，App 内不编译任何模型/数据库密钥。
- 工单创建必须有确认页，展示标题、描述、优先级后再提交。
- 请求带 `request_id`，避免重复点击造成重复工单；后端同时支持 `Idempotency-Key`。
- 第一版可先非流式，业务正确后再加 SSE。

## 目录规划

```
lib/
├── app/            routes / bindings / theme
├── core/           network(Dio+拦截器) / storage / models
├── features/       auth / assistant / tickets
└── main.dart
```

沿用 Flutter + GetX 的组织方式，重点在 API、模型、状态管理与 UI 分层，不堆架构框架。

## 创建项目（Phase 5 开始时）

```bash
cd mobile
flutter create --org com.example.eaa --platforms ios,android .
```

创建后确认 `.gitignore` 已覆盖 `build/`、`.dart_tool/`、`ios/Pods/`、`android/.gradle/`。

API Base URL 走 `--dart-define`，不要硬编码到代码里：

```bash
flutter run --dart-define=API_BASE_URL=http://127.0.0.1:8000
```
