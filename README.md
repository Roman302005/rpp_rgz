# Потребительское кредитование

[![pipeline](https://github.com/Roman302005/rpp_rgz/actions/workflows/pipeline.yml/badge.svg?branch=main)](https://github.com/Roman302005/rpp_rgz/actions/workflows/pipeline.yml)

РГЗ по дисциплине «Разработка программных приложений», вариант 13. Ключевая сущность — кредитная заявка.
Стек: Python 3.12, FastAPI, SQLAlchemy, PostgreSQL 16, Docker, GitHub Actions.

Модель процесса: [BPMN](docs/process.png), [диаграмма состояний](docs/states.png),
[таблица переходов](docs/transitions.md).

## Запуск (PowerShell)

```powershell
$env:POSTGRES_PASSWORD = "<пароль>"
docker compose up -d --build
irm http://localhost:8000/health
docker compose down        # с ключом -v удаляются и данные
```

Документация API: http://localhost:8000/docs

Роль передаётся в заголовке `X-Role` (client, expert, security, back_office, system),
имя исполнителя латиницей — в `X-Actor`.

## Проверки

```powershell
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
ruff check .
docker run -d --name test-db -p 5432:5432 -e POSTGRES_USER=credit -e POSTGRES_DB=credit -e POSTGRES_PASSWORD=$env:POSTGRES_PASSWORD postgres:16-alpine
python -m scripts.create_schema
pytest
```
