from contextlib import asynccontextmanager
from pathlib import Path

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.socketio_server import sio


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Alembic is the only owner of database schema changes.
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.UPLOAD_DIR, "avatars").mkdir(parents=True, exist_ok=True)
    Path(settings.UPLOAD_DIR, "portfolio").mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="SeuServiço API",
    description="Conecta clientes a prestadores de serviços locais",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(api_router)
app.mount(f"/{settings.UPLOAD_DIR}", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")
socket_app = socketio.ASGIApp(sio, other_asgi_app=app)


@app.get("/", tags=["Health"])
def health():
    return {"status": "ok", "service": settings.APP_NAME}


@app.get("/api/v1/categories", tags=["Categories"])
def get_categories():
    from app.core.config import CATEGORIES
    return CATEGORIES
