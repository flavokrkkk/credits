from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, StrictInt, StringConstraints

from app import service
from app.db import create_pool, init_schema

Identifier = Annotated[
    str, StringConstraints(min_length=1, max_length=128, pattern=r"^[^\x00]+$")
]


class TopupRequest(BaseModel):
    user_id: Identifier
    payment_id: Identifier
    amount: StrictInt = Field(gt=0, le=1_000_000_000)


class GenerationRequest(BaseModel):
    user_id: Identifier


class CompleteRequest(BaseModel):
    ok: StrictBool


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = create_pool()
    pool.open(wait=True)
    init_schema(pool)
    app.state.pool = pool
    yield
    pool.close()


app = FastAPI(title="Кредиты и генерации", lifespan=lifespan)


def error(status_code: int):
    def handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=status_code)

    return handler


app.add_exception_handler(service.NotEnoughCredits, error(402))
app.add_exception_handler(service.GenerationNotFound, error(404))
app.add_exception_handler(service.Conflict, error(409))




@app.post("/topup")
def topup(body: TopupRequest, request: Request):
    with request.app.state.pool.connection() as conn:
        balance = service.topup(conn, body.user_id, body.payment_id, body.amount)
    return {"user_id": body.user_id, "balance": balance}


@app.post("/generations", status_code=201)
def create_generation(body: GenerationRequest, request: Request):
    with request.app.state.pool.connection() as conn:
        generation = service.create_generation(conn, body.user_id)
    return generation


@app.post("/generations/{generation_id}/complete")
def complete_generation(generation_id: int, body: CompleteRequest, request: Request):
    with request.app.state.pool.connection() as conn:
        generation = service.complete_generation(conn, generation_id, body.ok)
    return generation


@app.get("/balance")
def balance(user_id: Annotated[Identifier, Query()], request: Request):
    with request.app.state.pool.connection() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        current = service.get_user_balance(conn, user_id)
        operations = service.get_operations(conn, user_id)
    return {"user_id": user_id, "balance": current, "operations": operations}
