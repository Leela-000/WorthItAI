from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import engine, Base
from routes.idea_routes import router as idea_router
from routes.conversation_routes import router as conversation_router

from dotenv import load_dotenv
load_dotenv()

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="WorthIt AI")

# CORS configuration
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
    "https://worth-it-ai.vercel.app"
],
    allow_origin_regex=r"https://worth-it-[a-z0-9]+-innovexa-06fc\.vercel\.app",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
app.include_router(
    idea_router,
    prefix="/api/ideas",
    tags=["Ideas"]
)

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
