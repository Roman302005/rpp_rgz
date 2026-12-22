"""Создание таблиц БД: python -m scripts.create_schema."""
from app.db import Base, engine

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("Таблицы созданы:", ", ".join(Base.metadata.tables))
