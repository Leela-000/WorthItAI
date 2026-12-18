from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from . import models
from .routes import router


# Initialize the separate MVP database
Base.metadata.create_all(bind=engine)


# Create FastAPI application
app = FastAPI(
    title="WorthIt AI - MVP Feature Recommendation",
    description=(
        "AI-powered startup MVP feature recommendations, "
        "feature prioritization, and development roadmaps."
    ),
    version="1.0.0"
)


# Allow requests from the independent MVP frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://localhost:5176",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
        "http://127.0.0.1:5176",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
   
# Register MVP API routes
app.include_router(router)


@app.get("/")
def home():
    return {
        "message": "WorthIt AI MVP Recommendation API is running.",
        "status": "success"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "module": "MVP Feature Recommendation"
    }