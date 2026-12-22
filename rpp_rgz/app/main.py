"""HTTP-интерфейс сервиса кредитных заявок."""
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app import service
from app.db import CreditApplication, Status, get_session
from app.errors import AppError
from app.schemas import (
    ActionRequest,
    ActionsOut,
    ApplicationCreate,
    ApplicationList,
    ApplicationOut,
    ErrorOut,
    HealthOut,
    HistoryOut,
)
from app.states import Action, Role

app = FastAPI(
    title="Потребительское кредитование",
    responses={code: {"model": ErrorOut} for code in (403, 404, 409, 422, 503)},
)

SessionDep = Annotated[Session, Depends(get_session)]
RoleHeader = Annotated[Role, Header(alias="X-Role")]
ActorHeader = Annotated[str, Header(alias="X-Actor", min_length=1, max_length=100)]

URL = "/api/v1/credit-applications"


def error(status_code: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse({"error": code, "detail": detail}, status_code)


@app.exception_handler(AppError)
def on_app_error(request: Request, exc: AppError):
    return error(exc.status_code, exc.code, exc.detail)


@app.exception_handler(RequestValidationError)
def on_validation_error(request: Request, exc: RequestValidationError):
    detail = "; ".join(
        f"{'.'.join(str(part) for part in e['loc'])}: {e['msg']}" for e in exc.errors())
    return error(422, "validation_error", detail)


@app.exception_handler(HTTPException)
def on_http_error(request: Request, exc: HTTPException):
    return error(exc.status_code, "http_error", str(exc.detail))


@app.exception_handler(OperationalError)
def on_db_error(request: Request, exc: OperationalError):
    return error(503, "db_unavailable", "База данных недоступна")


@app.exception_handler(Exception)
def on_unexpected_error(request: Request, exc: Exception):
    return error(500, "internal_error", "Внутренняя ошибка сервера")


@app.get("/health")
def health(session: SessionDep) -> HealthOut:
    session.execute(text("SELECT 1"))
    return HealthOut()


@app.post(URL, status_code=201, response_model=ApplicationOut)
def create(data: ApplicationCreate, role: RoleHeader, actor: ActorHeader, session: SessionDep):
    return service.create_application(session, data, role, actor)


@app.get(URL, response_model=ApplicationList)
def get_list(
    session: SessionDep,
    status: Annotated[list[Status] | None, Query()] = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    client_name: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    query = select(CreditApplication)
    if status:
        query = query.where(CreditApplication.status.in_(status))
    if created_from:
        query = query.where(CreditApplication.created_at >= created_from)
    if created_to:
        query = query.where(CreditApplication.created_at <= created_to)
    if client_name:
        query = query.where(CreditApplication.client_name.icontains(client_name, autoescape=True))
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    items = session.scalars(
        query.order_by(CreditApplication.created_at.desc(), CreditApplication.id)
        .limit(limit).offset(offset)).all()
    return {"items": items, "total": total}


@app.get(URL + "/{application_id}", response_model=ApplicationOut)
def get_one(application_id: uuid.UUID, session: SessionDep):
    return service.get_application(session, application_id)


@app.get(URL + "/{application_id}/actions")
def get_actions(application_id: uuid.UUID, role: RoleHeader, session: SessionDep) -> ActionsOut:
    application = service.get_application(session, application_id)
    return ActionsOut(actions=service.available_actions(application, role))


@app.post(URL + "/{application_id}/actions/{action}", response_model=ApplicationOut)
def perform_action(application_id: uuid.UUID, action: Action, data: ActionRequest,
                   role: RoleHeader, actor: ActorHeader, session: SessionDep):
    return service.perform_action(session, application_id, action, data, role, actor)


@app.get(URL + "/{application_id}/history", response_model=list[HistoryOut])
def get_history(application_id: uuid.UUID, session: SessionDep):
    return service.get_history(session, application_id)
