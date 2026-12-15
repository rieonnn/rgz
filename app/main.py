
import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app import service
from app.db import get_db
from app.errors import AppError, ForbiddenError
from app.schemas import (
    ActionList,
    ActionRequest,
    ErrorOut,
    HealthOut,
    HistoryOut,
    RequestCreate,
    RequestList,
    RequestOut,
)
from app.states import ROLES, get_state

app = FastAPI(title="Согласование закупок", version="1.0.0")
router = APIRouter(
    prefix="/api/v1/purchase-requests",
    tags=["purchase-requests"],
    responses={code: {"model": ErrorOut} for code in (403, 404, 409, 422)},
)

Db = Annotated[Session, Depends(get_db)]
Actor = Annotated[str, Header(alias="X-Actor", min_length=1, max_length=100)]


def get_role(x_role: Annotated[str, Header(alias="X-Role")]) -> str:
    if x_role not in ROLES:
        raise ForbiddenError(f"Неизвестная роль '{x_role}'")
    return x_role


Role = Annotated[str, Depends(get_role)]


def error_response(
    status_code: int, code: str, detail: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"error": code, "detail": detail}, headers=headers
    )


@app.exception_handler(AppError)
def handle_app_error(_: Request, exc: AppError):
    return error_response(exc.status_code, exc.code, exc.detail)


@app.exception_handler(RequestValidationError)
def handle_validation_error(_: Request, exc: RequestValidationError):
    detail = "; ".join(
        f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors()
    )
    return error_response(422, "validation_error", detail)


@app.exception_handler(HTTPException)
def handle_http_error(_: Request, exc: HTTPException):
    codes = {404: "not_found", 405: "method_not_allowed"}
    return error_response(
        exc.status_code, codes.get(exc.status_code, "http_error"), str(exc.detail), exc.headers
    )


@app.exception_handler(OperationalError)
def handle_db_error(_: Request, exc: OperationalError):
    return error_response(503, "db_unavailable", "База данных недоступна")


@app.get("/health", response_model=HealthOut, responses={503: {"model": ErrorOut}})
def health(db: Db) -> HealthOut:
    db.execute(text("SELECT 1"))
    return HealthOut(status="ok", db="ok")


@router.post("", status_code=201, response_model=RequestOut)
def create(payload: RequestCreate, db: Db, role: Role, actor: Actor):
    return service.create_request(db, payload, role, actor)


@router.get("", response_model=RequestList)
def list_items(
    db: Db,
    status: Annotated[list[str] | None, Query()] = None,
    created_from: date | None = None,
    created_to: date | None = None,
    department: str | None = None,
    supplier_name: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = service.list_requests(
        db, status, created_from, created_to, department, supplier_name, limit, offset
    )
    return {"items": items, "total": total}


@router.get("/{request_id}", response_model=RequestOut)
def get_item(request_id: uuid.UUID, db: Db):
    return service.get_request(db, request_id)


@router.get("/{request_id}/actions", response_model=ActionList)
def get_actions(request_id: uuid.UUID, db: Db, role: Role):
    request = service.get_request(db, request_id)
    actions = get_state(request.status).available_actions(role)
    return {"status": request.status, "role": role, "actions": actions}


@router.post("/{request_id}/actions/{action}", response_model=RequestOut)
def do_action(
    request_id: uuid.UUID,
    action: str,
    db: Db,
    role: Role,
    actor: Actor,
    payload: ActionRequest | None = None,
):
    return service.perform_action(db, request_id, action, payload or ActionRequest(), role, actor)


@router.get("/{request_id}/history", response_model=list[HistoryOut])
def history(request_id: uuid.UUID, db: Db):
    return service.get_history(db, request_id)


app.include_router(router)
