.PHONY: help up down up-dev restart logs stats test lint format build clean shell-mcp shell-loader

DEFAULT: help

help: ## Показать доступные команды
	@echo "1C RAG MCP — Управление проектом"
	@echo ""
	@echo "Использование: make <command>"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ─── Docker ───
up: ## Запустить все сервисы (production)
	docker compose up -d

up-dev: ## Запустить все сервисы + Inspector (development)
	docker compose --profile dev up -d

down: ## Остановить все сервисы
	docker compose down

restart: down up ## Перезапустить все сервисы

build: ## Пересобрать Docker образы
	docker compose build

logs: ## Показать логи (make logs service=mcp-server)
	docker compose logs -f $(service)

stats: ## Потребление ресурсов контейнерами
	docker stats --no-stream

clean: ## Остановить и удалить все данные (включая volumes)
	docker compose down -v --remove-orphans

# ─── Development ───
test: ## Запустить тесты
	pytest tests/ -v --ignore=tests/test_mcp_integration.py

test-integration: ## Запустить интеграционные тесты
	pytest tests/test_mcp_integration.py -v

test-cov: ## Запустить тесты с покрытием
	pytest tests/ -v --ignore=tests/test_mcp_integration.py \
		--cov=mcp --cov=loader --cov=embeddings --cov=common \
		--cov-report=html --cov-report=term-missing

lint: ## Проверка линтером
	ruff check mcp/ loader/ embeddings/ common/

format: ## Форматирование кода
	ruff format mcp/ loader/ embeddings/ common/

# ─── Docker shells ───
shell-mcp: ## Bash в контейнере MCP сервера
	docker compose exec mcp-server sh

shell-loader: ## Bash в контейнере Loader
	docker compose exec loader sh

shell-embedding: ## Bash в контейнере Embedding Service
	docker compose exec embedding-service sh
