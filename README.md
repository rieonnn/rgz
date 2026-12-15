# Согласование закупок (РГЗ, вариант 1)

![pipeline](https://github.com/rieonnn/rgz/actions/workflows/pipeline.yml/badge.svg?branch=main)

Учебное приложение для обработки заявок на закупку: FastAPI, SQLAlchemy 2.x,
PostgreSQL 16, Docker Compose, GitHub Actions.

## Запуск

```bash
cp .env.example .env          
docker compose up -d --build
docker compose ps -a
```

В PowerShell скопируйте шаблон командой `Copy-Item .env.example .env`
и заполните пароль в `.env` перед запуском Compose.

Документация API: http://localhost:8000/docs, проверка состояния: http://localhost:8000/health.

Остановка: `docker compose down` (с удалением данных: `docker compose down -v`).

## Тесты

Тестам нужен PostgreSQL. Отдельный контейнер на порту 5433:

```bash
docker run -d --name pgtest -e POSTGRES_PASSWORD=test -e POSTGRES_DB=purchases -p 5433:5432 postgres:16-alpine
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
export POSTGRES_PASSWORD=test POSTGRES_PORT=5433
# PowerShell: $env:POSTGRES_PASSWORD="test"; $env:POSTGRES_PORT="5433"
python -m scripts.create_schema
pytest -v
ruff check .
```

## Роли (заголовок X-Role)

`initiator`, `manager`, `finance`, `procurement`, `system`. Имя исполнителя передаётся
в заголовке `X-Actor` (латиницей: HTTP-заголовки не рассчитаны на кириллицу).

## Структура

| Путь | Содержимое |
|---|---|
| `docs/` | BPMN, диаграмма состояний, таблица переходов, вариант конвейера «до» |
| `app/` | приложение FastAPI |
| `scripts/` | создание схемы БД, smoke-тест |
| `tests/` | тесты pytest |

Откройте `docs/purchase_request.bpmn` в BPMN-редакторе, а
`docs/state_diagram.drawio` — в diagrams.net. PNG-версии лежат рядом.
