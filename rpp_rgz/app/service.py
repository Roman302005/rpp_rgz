"""Операции с заявками: каждая выполняется в одной транзакции."""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import CreditApplication, HistoryRecord, Status
from app.errors import Forbidden, NotFound
from app.schemas import ActionRequest, ApplicationCreate
from app.states import ACTION_ROLE, Action, Role, state_of


def get_application(session: Session, application_id: uuid.UUID,
                    lock: bool = False) -> CreditApplication:
    application = session.get(CreditApplication, application_id, with_for_update=lock)
    if application is None:
        raise NotFound(f"Заявка {application_id} не найдена")
    return application


def create_application(session: Session, data: ApplicationCreate,
                       role: Role, actor: str) -> CreditApplication:
    if role != Role.CLIENT:
        raise Forbidden("Создать заявку может только client")
    application = CreditApplication(status=Status.DRAFT, **data.model_dump(exclude={"comment"}))
    session.add(application)
    session.flush()
    session.add(HistoryRecord(
        application_id=application.id, action="create", from_status=None,
        to_status=application.status, actor_role=role, actor=actor, comment=data.comment))
    session.commit()
    return application


def perform_action(session: Session, application_id: uuid.UUID, action: Action,
                   data: ActionRequest, role: Role, actor: str) -> CreditApplication:
    # строка блокируется, чтобы параллельные проверки не потеряли результат друг друга
    application = get_application(session, application_id, lock=True)
    if ACTION_ROLE[action] != role:
        raise Forbidden(f"Роль {role} не имеет права на действие {action}")
    from_status = application.status
    getattr(state_of(application), action)(data)
    session.add(HistoryRecord(
        application_id=application.id, action=action, from_status=from_status,
        to_status=application.status, actor_role=role, actor=actor, comment=data.comment))
    session.commit()
    return application


def available_actions(application: CreditApplication, role: Role) -> list[Action]:
    return [a for a in state_of(application).actions() if ACTION_ROLE[a] == role]


def get_history(session: Session, application_id: uuid.UUID) -> list[HistoryRecord]:
    get_application(session, application_id)
    return list(session.scalars(
        select(HistoryRecord)
        .where(HistoryRecord.application_id == application_id)
        .order_by(HistoryRecord.id)))
