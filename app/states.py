"""Модель состояний кредитной заявки (паттерн «Состояние»)."""
from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from app.db import CheckResult, CreditApplication, Status
from app.errors import ActionNotAllowed, ConditionFailed

if TYPE_CHECKING:
    from app.schemas import ActionRequest

INCOME_PROOF_FROM = 500_000  # заявки на большую сумму одобряются только со справкой о доходах


class Role(StrEnum):
    CLIENT = "client"
    EXPERT = "expert"
    SECURITY = "security"
    BACK_OFFICE = "back_office"
    SYSTEM = "system"


class Action(StrEnum):
    SUBMIT = "submit"
    COMPLETE_SCORING = "complete_scoring"
    COMPLETE_SECURITY = "complete_security"
    APPROVE = "approve"
    REJECT = "reject"
    SEND_BACK = "send_back"
    ACCEPT = "accept"
    ISSUE = "issue"
    CANCEL = "cancel"
    EXPIRE = "expire"


ACTION_ROLE = {
    Action.SUBMIT: Role.CLIENT,
    Action.COMPLETE_SCORING: Role.EXPERT,
    Action.COMPLETE_SECURITY: Role.SECURITY,
    Action.APPROVE: Role.EXPERT,
    Action.REJECT: Role.EXPERT,
    Action.SEND_BACK: Role.EXPERT,
    Action.ACCEPT: Role.CLIENT,
    Action.ISSUE: Role.BACK_OFFICE,
    Action.CANCEL: Role.CLIENT,
    Action.EXPIRE: Role.SYSTEM,
}


class State:
    """Базовое состояние: ни одно действие не допускается."""

    status: Status

    def __init__(self, application: CreditApplication):
        self.application = application

    @classmethod
    def actions(cls) -> list[Action]:
        """Действия, которые переопределил класс состояния."""
        return [a for a in Action if getattr(cls, a) is not getattr(State, a)]

    def _deny(self, data: ActionRequest) -> None:
        raise ActionNotAllowed(f"Действие недопустимо в состоянии {self.status}")

    submit = complete_scoring = complete_security = _deny
    approve = reject = send_back = accept = issue = cancel = expire = _deny


class Closable(State):
    """Общие действия состояний, в которых банк ждёт ответа клиента."""

    def cancel(self, data: ActionRequest) -> None:
        self.application.status = Status.CANCELLED

    def expire(self, data: ActionRequest) -> None:
        self.application.status = Status.EXPIRED


class Draft(Closable):
    status = Status.DRAFT

    def submit(self, data: ActionRequest) -> None:
        for field in ("amount", "term_months", "purpose", "income_confirmed"):
            value = getattr(data, field)
            if value is not None:
                setattr(self.application, field, value)
        # после доработки обе проверки проводятся заново
        self.application.scoring_result = None
        self.application.security_result = None
        self.application.status = Status.ON_CHECK


class OnCheck(State):
    status = Status.ON_CHECK

    def complete_scoring(self, data: ActionRequest) -> None:
        self._complete("scoring_result", data.result)

    def complete_security(self, data: ActionRequest) -> None:
        self._complete("security_result", data.result)

    def _complete(self, field: str, result: CheckResult | None) -> None:
        app = self.application
        if result is None:
            raise ConditionFailed("Не указан результат проверки result")
        if getattr(app, field) is not None:
            raise ConditionFailed("Эта проверка уже завершена")
        setattr(app, field, result)
        if app.scoring_result is not None and app.security_result is not None:
            app.status = Status.ON_DECISION


class OnDecision(State):
    status = Status.ON_DECISION

    def approve(self, data: ActionRequest) -> None:
        app = self.application
        if CheckResult.FAILED in (app.scoring_result, app.security_result):
            raise ConditionFailed("Одобрить можно только заявку с пройденными проверками")
        if app.amount > INCOME_PROOF_FROM and not app.income_confirmed:
            raise ConditionFailed(
                f"Для суммы больше {INCOME_PROOF_FROM} руб. нужна справка о доходах")
        app.status = Status.OFFER_SENT

    def reject(self, data: ActionRequest) -> None:
        self.application.status = Status.REJECTED

    def send_back(self, data: ActionRequest) -> None:
        self.application.status = Status.DRAFT


class OfferSent(Closable):
    status = Status.OFFER_SENT

    def accept(self, data: ActionRequest) -> None:
        self.application.status = Status.SIGNED


class Signed(State):
    status = Status.SIGNED

    def issue(self, data: ActionRequest) -> None:
        self.application.status = Status.ISSUED


class Issued(State):
    status = Status.ISSUED


class Rejected(State):
    status = Status.REJECTED


class Cancelled(State):
    status = Status.CANCELLED


class Expired(State):
    status = Status.EXPIRED


STATES: dict[str, type[State]] = {
    cls.status: cls
    for cls in (Draft, OnCheck, OnDecision, OfferSent, Signed,
                Issued, Rejected, Cancelled, Expired)
}


def state_of(application: CreditApplication) -> State:
    """Восстановить объект состояния по значению status."""
    return STATES[application.status](application)
