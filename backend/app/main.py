from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import ai, auth, compliance, convert, exports, generate, geometry, projects, vastu
from app.config import get_settings
from app.core.auth import ensure_default_org_and_admin
from app.db import Base, SessionLocal, engine
from app.models.db_models import RegulatoryRule
from app.services.compliance_engine import load_seeded_rules


def _seed_regulatory_rules() -> None:
    db = SessionLocal()
    try:
        ensure_default_org_and_admin(db)
        if db.query(RegulatoryRule).count() == 0:
            for item in load_seeded_rules():
                db.add(RegulatoryRule(**item))
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _seed_regulatory_rules()
    yield


settings = get_settings()

app = FastAPI(
    title="VastuCAD API",
    description="AI-Powered Architectural Design & Tamil Nadu Building Compliance Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(projects.router, prefix=API_PREFIX)
app.include_router(geometry.router, prefix=API_PREFIX)
app.include_router(generate.router, prefix=API_PREFIX)
app.include_router(compliance.router, prefix=API_PREFIX)
app.include_router(vastu.router, prefix=API_PREFIX)
app.include_router(convert.router, prefix=API_PREFIX)
app.include_router(exports.router, prefix=API_PREFIX)
app.include_router(ai.router, prefix=API_PREFIX)


@app.get("/health")
def health():
    return {"status": "ok", "service": "VastuCAD API", "version": "1.0.0"}
