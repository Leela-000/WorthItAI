
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base
import models
from routes.idea_routes import router as idea_router
from routes.conversation_routes import router as conversation_router

app = FastAPI(title="WorthIt AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5174",
        "http://localhost:5173",
    ],
    allow_origin_regex=r"https://worth-it-[a-z0-9]+-innovexa-06fc\.vercel\.app",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    idea_router,
    prefix="/api/ideas",
    tags=["Ideas"]
)

app.include_router(
    conversation_router,
    prefix="/api/conversations",
    tags=["Conversational Advisor"]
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
