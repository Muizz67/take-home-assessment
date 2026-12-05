from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import auth, claims, dashboard, workflow
from app.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Prototype: create tables at startup instead of running migrations.
    Base.metadata.create_all(engine)
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    if settings.seed_demo_data:
        with SessionLocal() as db:
            seed(db)
    yield


app = FastAPI(title="Claims Management System", version="0.1.0", lifespan=lifespan)

for module in (auth, claims, workflow, dashboard):
    app.include_router(module.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok"}
