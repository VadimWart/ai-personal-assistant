from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from db import Base, engine
from routers import chat, documents, memory


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all DB tables on startup (PostgreSQL)
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="AI Personal Assistant API",
    description="Personal AI assistant with role switching, RAG, and long-term memory.",
    version="0.2.0",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5500",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(memory.router)


@app.get("/health")
def health():
    return {"status": "ok", "version": "0.2.0"}