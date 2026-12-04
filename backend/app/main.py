
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.auth import router as auth_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.candidates import router as candidates_router
from app.api.v1.agent_settings import router as agent_settings_router
from app.api.v1.matching import router as matching_router
from app.api.v1.job_discovery import router as job_discovery_router
from app.api.v1.applications import router as applications_router
from app.api.v1.resumes import router as resumes_router
from app.api.v1.resume_selection import router as resume_selection_router
from app.api.v1.application_qa import router as application_qa_router
from app.api.v1.browser_automation import router as browser_automation_router
from app.services.browser_session_manager import BrowserSessionManager


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.browser_session_manager = BrowserSessionManager()

    try:
        yield
    finally:
        app.state.browser_session_manager.shutdown()
        del app.state.browser_session_manager


app = FastAPI(
    title="AI Job Hunter",
    description="AI-powered job discovery and application management system",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
def home():
    return {
        "message": "Welcome to AI Job Hunter!",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


app.include_router(auth_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(candidates_router, prefix="/api/v1")
app.include_router(agent_settings_router, prefix="/api/v1")
app.include_router(matching_router, prefix="/api/v1")
app.include_router(job_discovery_router, prefix="/api/v1")
app.include_router(applications_router, prefix="/api/v1")
app.include_router(resumes_router, prefix="/api/v1")
app.include_router(resume_selection_router, prefix="/api/v1")
app.include_router(application_qa_router, prefix="/api/v1")
app.include_router(browser_automation_router, prefix="/api/v1")
