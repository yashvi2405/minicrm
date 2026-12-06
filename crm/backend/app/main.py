from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import *  # noqa: F403
from app.routers import analytics, auth, employees, followups, leads, public, students

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
SAMPLE_LEADS_CSV = FRONTEND_DIST / "sample-leads.csv"
SAMPLE_LEADS_CSV_SOURCE = PROJECT_ROOT / "frontend" / "public" / "sample-leads.csv"


def create_app(
    database_engine: Engine = engine,
    session_factory: sessionmaker[Session] = SessionLocal,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(bind=database_engine)
        with session_factory() as db:
            auth.create_bootstrap_admin(db)
        yield
        database_engine.dispose()

    application = FastAPI(
        title=settings.app_name,
        description="A secure, role-based customer and lead management system",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.state.session_factory = session_factory
    application.state.public_enquiry_submission_times = {}
    application.state.public_enquiry_submission_lock = Lock()
    asset_directory = FRONTEND_DIST / "assets"
    if asset_directory.exists():
        application.mount("/assets", StaticFiles(directory=asset_directory), name="frontend-assets")
    application.include_router(auth.router)
    application.include_router(employees.router)
    application.include_router(leads.router)
    application.include_router(followups.router)
    application.include_router(analytics.router)
    application.include_router(public.router)
    application.include_router(students.router)

    @application.get("/health")
    def health_check() -> dict[str, str]:
        """Confirm that the FastAPI application is available."""
        return {"status": "ok"}

    @application.get("/database-health")
    def database_health() -> dict[str, str]:
        """Run a simple query to verify the SQLite connection."""
        with database_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"database": "ok"}

    @application.get("/sample-leads.csv", include_in_schema=False)
    def download_sample_leads():
        sample_path = SAMPLE_LEADS_CSV if SAMPLE_LEADS_CSV.is_file() else SAMPLE_LEADS_CSV_SOURCE
        if not sample_path.is_file():
            return HTMLResponse("Sample CSV is unavailable until the frontend is built.", status_code=404)
        return FileResponse(
            sample_path,
            media_type="text/csv",
            filename="sample-leads.csv",
        )

    @application.get("/", include_in_schema=False)
    @application.get("/{frontend_path:path}", include_in_schema=False)
    def serve_frontend(frontend_path: str = ""):
        index_file = FRONTEND_DIST / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
        return HTMLResponse(
            "MiniCRM frontend is not built. Run `npm install` and `npm run build` in the frontend folder.",
            status_code=503,
        )

    return application


app = create_app()

