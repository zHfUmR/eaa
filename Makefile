SHELL := /bin/bash
COMPOSE := docker compose -f deploy/compose.yaml

.PHONY: help env up down ps logs migrate revision api test lint fmt shell-db bootstrap

help:
	@echo "make env        复制 .env 示例（不覆盖已有文件）"
	@echo "make up         启动 Postgres + Redis"
	@echo "make down       停止并移除容器（保留数据卷）"
	@echo "make migrate    执行 Alembic 迁移"
	@echo "make revision   自动生成迁移脚本 m=\"说明\""
	@echo "make api        本地启动 FastAPI（热重载）"
	@echo "make test       运行后端测试"
	@echo "make lint       运行 ruff 检查"
	@echo "make fmt        格式化代码"
	@echo "make shell-db   进入 psql"

env:
	@[ -f deploy/.env ] || cp deploy/.env.example deploy/.env
	@[ -f backend/.env ] || cp backend/.env.example backend/.env
	@echo "已准备 deploy/.env 与 backend/.env，请替换 JWT_SECRET"

up:
	$(COMPOSE) up -d

down:
	$(COMPOSE) down

ps:
	$(COMPOSE) ps

logs:
	$(COMPOSE) logs -f --tail=100

migrate:
	cd backend && uv run alembic upgrade head

revision:
	cd backend && uv run alembic revision --autogenerate -m "$(m)"

api:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

test:
	cd backend && uv run pytest -q

lint:
	cd backend && uv run ruff check .

fmt:
	cd backend && uv run ruff format .

shell-db:
	$(COMPOSE) exec postgres psql -U app -d enterprise_ai

bootstrap: env up
	cd backend && uv sync && uv run alembic upgrade head
	@echo "后端已就绪：make api"
