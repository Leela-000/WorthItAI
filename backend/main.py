
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base
import models
from routes.idea_routes import router as idea_router

app = FastAPI(title="WorthIt AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://worthit-ai.vercel.app",
        "https://worth-it-m4mri2vc9-innovexa-06fc.vercel.app",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    idea_router,
    prefix="/api/ideas",
    tags=["Ideas"]
)

# Create database tables
Base.metadata.create_all(bind=engine)


@app.get("/")
def home():
    return {
        "message": "Welcome to WorthIt AI Backend!"
    }


@app.get("/api/health")
def health():
    return {
        "status": "Backend is working successfully"
    }
