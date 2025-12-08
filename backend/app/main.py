from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from app.retell_handler import handle_retell_websocket
from app.routers import config, calls, webhook
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    await init_db()
    yield


app = FastAPI(
    title="AI Voice Agent API",
    description="Backend API for AI Voice Agent Tool - Logistics Dispatch System",
    version="1.0.0",
    lifespan=lifespan
)

# Include routers
app.include_router(config.router)
app.include_router(calls.router)
app.include_router(webhook.router)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for Retell AI WebSocket connections
    allow_credentials=False,  # Must be False when allow_origins is ["*"]
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint to verify the API is running."""
    return {"status": "healthy", "message": "API is running"}


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": "AI Voice Agent API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.websocket("/llm-websocket/{call_id}")
async def retell_websocket_endpoint(websocket: WebSocket, call_id: str):
    """
    WebSocket endpoint for Retell AI Custom LLM integration.
    
    This endpoint handles the Retell AI WebSocket protocol:
    - Receives call config and transcript updates
    - Streams OpenAI responses back to Retell
    """
    await handle_retell_websocket(websocket, call_id)
