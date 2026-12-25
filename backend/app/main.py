from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import auth, carts, orders, restaurants
from app.core.config import settings
from app.core.database import engine
from app.core.exceptions import AppError
from app.mcp_server.server import mcp, mcp_asgi
from app.api import auth, carts, chat, orders, restaurants


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",")],
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(AppError)
async def app_error(_: Request, e: AppError):
    return JSONResponse(status_code=e.status,
                        content={"error": {"code": e.code, "message": e.message, "details": e.details}})


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    with engine.connect() as c:
        c.execute(text("SELECT id FROM restaurants LIMIT 1"))
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(restaurants.router)
app.include_router(carts.router)
app.include_router(orders.router)
app.include_router(chat.router)

app.mount("/", mcp_asgi)   # MUST stay last: serves /mcp