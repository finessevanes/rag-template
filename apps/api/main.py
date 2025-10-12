#!/usr/bin/env python3
"""
FastAPI server for RAG system.

Usage:
    uvicorn apps.api.main:app --reload
    # API docs: http://localhost:8000/docs
"""

import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
import json
import numpy as np
import faiss
from openai import OpenAI

# Load environment variables
load_dotenv()

# Import your existing RAG functions
from rag_simple_instrumented import retrieve, generate_answer, load_index_and_chunks
from scripts.metrics.request_tracker import RequestMetricsTracker

# Import API components
from apps.api.routes import router
from apps.api.middleware import log_requests, validate_api_key
from apps.api import state


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup and shutdown events.

    This loads the FAISS index and chunks ONCE at startup,
    instead of loading them for every request (much faster!)
    """
    print("🚀 Starting up RAG API server...")

    # Load FAISS index and chunks
    print("📚 Loading index and chunks...")
    state.index, state.chunks = load_index_and_chunks()
    print(f"✓ Loaded {state.index.ntotal} vectors and {len(state.chunks)} chunks")

    # Initialize OpenAI client
    state.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    print(f"✓ Initialized OpenAI client????")
    print(f"OpenAI API key: {state.openai_client.api_key}")

    # Initialize metrics tracker
    state.metrics_tracker = RequestMetricsTracker()

    print("✅ Server ready!\n")

    yield  # Server runs here

    # Shutdown
    print("\n🛑 Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="RAG API",
    description="Retrieval-Augmented Generation API with Vector and Graph modes",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware (allows web UI to call API)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (development only!)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add custom middleware
app.middleware("http")(log_requests)
app.middleware("http")(validate_api_key)

# Include routers
app.include_router(router)

# Health check endpoint (no auth required)
@app.get("/health")
def health_check():
    """Check if server is running."""
    return {
        "status": "healthy",
        "index_loaded": state.index is not None,
        "chunks_count": len(state.chunks) if state.chunks else 0
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "apps.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True  # Auto-reload on code changes (dev only!)
    )