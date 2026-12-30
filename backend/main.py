import logging
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Load backend/.env before importing routes/agents so clients see configured keys
load_dotenv(Path(__file__).resolve().parent / ".env")

from database import engine, Base
from gtm_module.database import Base as GTMBase, engine as gtm_engine
from gtm_module import models as gtm_models  # noqa: F401 - ensure GTM table is registered on GTMBase
from gtm_module.routes import router as gtm_router
from mvp_module.database import Base as MVPBase, engine as mvp_engine
from mvp_module import models as mvp_models  # noqa: F401 - ensure MVP table is registered on MVPBase
from mvp_module.routes import router as mvp_router
from report_module.database import Base as ReportBase, engine as report_engine
from report_module import models as report_models  # noqa: F401 - ensure Report table is registered on ReportBase
from report_module.routes import router as report_router
from routes.idea_routes import router as idea_router
from routes.conversation_routes import router as conversation_router

from dotenv import load_dotenv
load_dotenv()

# Create database tables
logger = logging.getLogger(__name__)

# Create database tables (preserve existing DBs and initialize MVP, GTM, and Report DBs)
Base.metadata.create_all(bind=engine)
MVPBase.metadata.create_all(bind=mvp_engine)
GTMBase.metadata.create_all(bind=gtm_engine)
ReportBase.metadata.create_all(bind=report_engine)

app = FastAPI(title="WorthIt AI")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://worth-it-ai.vercel.app",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://localhost:5176",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
        "http://127.0.0.1:5176",
    ],
    allow_origin_regex=r"https://worth-it-[a-z0-9-]+(-innovexa-06fc)?\.vercel\.app",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred."},
    )

# Register API routes
app.include_router(
    idea_router,
    prefix="/api/ideas",
    tags=["Ideas"]
)
app.include_router(mvp_router)
app.include_router(gtm_router)
app.include_router(report_router)

app.include_router(
    conversation_router,
    prefix="/api/conversations",
    tags=["Conversational Advisor"],
)

@app.get("/")
def root():
    return {"message": "WorthIt AI Backend is running"}


@app.get("/api/health")
def health_check():
    return {"status": "Backend is working successfully"}
