"""Подключение к БД и таблицы."""
import os
import uuid
from collections.abc import Iterator
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    URL,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Sequence,
    String,
    create_engine,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Status(StrEnum):
    DRAFT = "draft"
    ON_CHECK = "on_check"
    ON_DECISION = "on_decision"
    OFFER_SENT = "offer_sent"
    SIGNED = "signed"
    ISSUED = "issued"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class CheckResult(StrEnum):
    PASSED = "passed"
    FAILED = "failed"


def one_of(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(v.value) for v in values)})"


class Base(DeclarativeBase):
    pass


number_seq = Sequence("credit_application_number_seq", metadata=Base.metadata)


class CreditApplication(Base):
    __tablename__ = "credit_applications"
    __table_args__ = (
        CheckConstraint(one_of("status", Status), name="ck_status"),
        CheckConstraint(one_of("scoring_result", CheckResult), name="ck_scoring_result"),
        CheckConstraint(one_of("security_result", CheckResult), name="ck_security_result"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(
        String(20), unique=True,
        server_default=text(f"'KZ-' || lpad(nextval('{number_seq.name}')::text, 6, '0')"),
    )
    status: Mapped[str] = mapped_column(String(20), index=True)
    client_name: Mapped[str] = mapped_column(String(200))
    amount: Mapped[int]
    term_months: Mapped[int]
    purpose: Mapped[str] = mapped_column(String(200))
    income_confirmed: Mapped[bool]
    # результаты параллельных ветвей; NULL — ветвь не завершена
    scoring_result: Mapped[str | None] = mapped_column(String(10))
    security_result: Mapped[str | None] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class HistoryRecord(Base):
    __tablename__ = "credit_application_history"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("credit_applications.id"), index=True)
    action: Mapped[str] = mapped_column(String(30))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    actor_role: Mapped[str] = mapped_column(String(20))
    actor: Mapped[str] = mapped_column(String(100))
    comment: Mapped[str | None] = mapped_column(String(1000))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now())


engine = create_engine(URL.create(
    "postgresql+psycopg",
    username="credit",
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.getenv("POSTGRES_HOST", "localhost"),
    database="credit",
), pool_pre_ping=True, connect_args={"connect_timeout": 3})


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
