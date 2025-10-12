# Phase 5: Enterprise Integration (App Clone) - Implementation Plan

**Audience**: Developers building production-ready RAG applications with web interfaces
**Prerequisites**: Completed Phase 1 (RAG), Phase 2 (GraphRAG), Phase 3 (Pipeline), Phase 4 (Metrics)
**Time estimate**: 6-10 hours (API: 4-5h, Web UI: 2-3h, Testing: 1-2h)

---

## Table of Contents
1. [Why Phase 5 Matters](#why-phase-5-matters)
2. [Architecture Overview](#architecture-overview)
3. [Core Concepts](#core-concepts)
4. [Implementation Components](#implementation-components)
   - [Implementation Notes: Key Bug Fixes](#implementation-notes-key-bug-fixes)
5. [Testing Strategy](#testing-strategy)
6. [Success Criteria](#success-criteria)

---

## Why Phase 5 Matters

### The Problem

After building your RAG system (Phases 1-4), you have a **powerful question-answering system**, but it has critical limitations:

**Current State**:
- ✗ Only runs in your terminal (command-line interface)
- ✗ Only YOU can use it, on YOUR computer
- ✗ Requires Python knowledge to operate
- ✗ Can't handle multiple users simultaneously
- ✗ No way to share with non-technical users
- ✗ Can't deploy to production for real users

**This is like building a amazing calculator but only being able to use it through Python code.**

### What Phase 5 Adds

Phase 5 transforms your terminal-based RAG system into a **production-ready web application**:

| Before (Phases 1-4) | After (Phase 5) |
|---------------------|-----------------|
| Terminal script | Web application |
| Single user | Multiple concurrent users |
| Local machine only | Deployable to cloud |
| Python required | Browser-based (any device) |
| No access control | API key authentication |
| Manual execution | Always-on server |
| Text-only interface | Rich visual UI with charts |

**Real-World Use Cases**:

1. **Research Lab**: 50 researchers need to search marine biology papers simultaneously
2. **Startup**: Build a "RAG-as-a-Service" platform for 100 law firms
3. **School Demo**: Present your project with a polished UI instead of live terminal coding
4. **Portfolio**: Show employers a deployable, production-ready system

---

## Architecture Overview

### Current State (Phase 4)

```
User (you)
  ↓
Terminal: python rag_simple.py
  ↓
Type question manually
  ↓
Get answer in terminal
  ↓
Only accessible on your machine
```

**Problems:**
- No concurrent users
- No remote access
- No API for other apps to use
- No visual interface

### Target State (Phase 5)

```
┌─────────────────────────────────────────────────────────────┐
│                       Internet                               │
└─────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  Web Browser│    │ Mobile App  │    │  Other APIs │
│   (User)    │    │   (User)    │    │ (3rd party) │
└─────────────┘    └─────────────┘    └─────────────┘
        │                   │                   │
        └───────────────────┼───────────────────┘
                            │
                            ▼
                ┌───────────────────────┐
                │   FastAPI Server      │
                │   (apps/api/main.py)  │
                └───────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
┏━━━━━━━━━━┓        ┏━━━━━━━━━━┓        ┏━━━━━━━━━━┓
┃   Auth   ┃        ┃  Router  ┃        ┃ Metrics  ┃
┃Middleware┃   →    ┃(Endpoints)┃   →    ┃ Tracker  ┃
┗━━━━━━━━━━┛        ┗━━━━━━━━━━┛        ┗━━━━━━━━━━┛
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
        ▼                   ▼                   ▼
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│ Vector RAG  │    │  GraphRAG   │    │   Metrics   │
│ (Phase 1)   │    │  (Phase 2)  │    │  (Phase 4)  │
└─────────────┘    └─────────────┘    └─────────────┘
```

**Benefits:**
- Multiple users can ask questions simultaneously
- Accessible from anywhere (web browser, mobile app)
- API for integrations (Slack bot, Zapier, custom apps)
- Authentication & security (API keys)
- Professional UI with visualizations
- Production-ready deployment

---

## Core Concepts

### 1. API (Application Programming Interface)

**What it is**: A "menu" of commands that other programs can use to interact with your RAG system.

#### Analogy: Restaurant Kitchen

- **Before (Terminal)**: You're the only cook, cooking for yourself in your home kitchen
- **After (API)**: You open a restaurant where customers (users) can order food (ask questions) from a menu (API endpoints), and the kitchen (server) serves them

#### How It Works

**Traditional Program (Terminal)**:
```python
# You run this directly
python rag_simple.py
> What do orcas eat?
> Orcas eat salmon...
```

**API Program (Server)**:
```python
# Server runs 24/7, accepts requests via HTTP

# Client sends:
POST /ask
{
  "question": "What do orcas eat?",
  "mode": "vector"
}

# Server responds:
{
  "answer": "Orcas eat salmon...",
  "citations": [...],
  "metrics": {"latency_ms": 1234}
}
```

#### Why It Matters

**APIs enable:**
- **Multiple clients**: Web browser, mobile app, Slack bot all talk to same API
- **Remote access**: Server in cloud, users anywhere in world
- **Language-agnostic**: Frontend can be JavaScript, Python, Swift - doesn't matter
- **Scalability**: Add caching, load balancing without changing clients

**Example Use Cases**:
- Your web UI calls API: `fetch('/ask', {method: 'POST', body: ...})`
- A Slack bot calls API: `requests.post('https://your-api.com/ask', ...)`
- A mobile app calls API: `URLSession.shared.dataTask(with: url, ...)`

---

### 2. FastAPI Framework

**What it is**: A Python library that makes creating web servers **extremely easy**.

#### Why FastAPI?

| Feature | Benefit |
|---------|---------|
| **Written in Python** | You already know Python! No new language. |
| **Auto-documentation** | Generates interactive API docs automatically (`/docs`) |
| **Type hints** | Catches bugs before runtime using Python's type system |
| **Async support** | Handle 1000+ concurrent users efficiently |
| **Industry-standard** | Used by Netflix, Microsoft, Uber for production APIs |

#### The Magic: From Function to API Endpoint

**Traditional Python function**:
```python
def ask_question(question: str, mode: str) -> dict:
    # ... your RAG logic ...
    return {"answer": "...", "citations": [...]}
```

**FastAPI turns this into a web endpoint**:
```python
from fastapi import FastAPI

app = FastAPI()

@app.post("/ask")
def ask_question(question: str, mode: str) -> dict:
    # ... same RAG logic ...
    return {"answer": "...", "citations": [...]}
```

**Now anyone can call it**:
```bash
curl -X POST "http://localhost:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"question": "What do orcas eat?", "mode": "vector"}'
```

#### FastAPI's Automatic Features

1. **Data Validation**: Automatically checks that `question` is a string, `mode` is valid
2. **Documentation**: Visit `/docs` for interactive API testing (like Postman, built-in!)
3. **Type Safety**: If you return wrong type, FastAPI catches it
4. **Error Handling**: Automatically formats errors as JSON

---

### 3. HTTP Request/Response Cycle

**What it is**: The fundamental way web browsers and servers communicate.

#### The Flow

```
1. User clicks "Ask Question" in web UI
   ↓
2. Browser sends HTTP request:
   POST /ask HTTP/1.1
   Host: your-api.com
   Content-Type: application/json
   X-API-Key: sk_abc123

   {"question": "What do orcas eat?", "mode": "vector"}
   ↓
3. FastAPI server receives request
   ↓
4. Middleware checks API key
   ↓
5. Router calls your RAG function
   ↓
6. RAG function returns answer
   ↓
7. Server sends HTTP response:
   HTTP/1.1 200 OK
   Content-Type: application/json

   {"answer": "Orcas eat salmon...", "citations": [...]}
   ↓
8. Browser displays answer to user
```

#### Key HTTP Concepts

**HTTP Methods** (Verbs):
- `GET`: Retrieve data ("Give me metrics")
- `POST`: Create/send data ("Here's my question, give me an answer")
- `PUT`: Update data ("Update this document")
- `DELETE`: Remove data ("Delete this API key")

**HTTP Status Codes**:
- `200 OK`: Success
- `400 Bad Request`: Client sent invalid data
- `401 Unauthorized`: Missing/invalid API key
- `500 Internal Server Error`: Server crashed

**Headers** (Metadata):
- `Content-Type: application/json`: "I'm sending JSON"
- `X-API-Key: sk_abc123`: "Here's my authentication"
- `Authorization: Bearer token123`: Alternative auth method

---

### 4. API Key Authentication

**What it is**: A secret token that identifies and authorizes users of your API.

#### Analogy: Gym Membership Card

- You can't just walk into a gym - you need to show your membership card
- The card proves you're a member and have paid
- Staff can scan it to see your usage (how many times you've visited)
- If you abuse the gym, they can deactivate your card

#### How It Works

**1. Generate API Keys**:
```python
import secrets

def generate_api_key():
    return f"sk_{secrets.token_urlsafe(32)}"

# Example output: sk_a3f5b8c9d2e1f4a7b6c9e8d7f6a5b4c3
```

**2. Store Keys (Database or Config)**:
```json
{
  "sk_a3f5b8c9d2e1f4a7b6c9e8d7f6a5b4c3": {
    "user": "marine_bio_lab",
    "created": "2025-10-10T00:00:00Z",
    "rate_limit": 1000,  // requests per day
    "requests_today": 245
  }
}
```

**3. Client Includes Key in Requests**:
```bash
curl -X POST "http://localhost:8000/ask" \
  -H "X-API-Key: sk_a3f5b8c9d2e1f4a7b6c9e8d7f6a5b4c3" \
  -d '{"question": "What do orcas eat?"}'
```

**4. Server Validates Key (Middleware)**:
```python
@app.middleware("http")
async def validate_api_key(request, call_next):
    api_key = request.headers.get("X-API-Key")

    if not api_key or api_key not in valid_keys:
        return JSONResponse(
            status_code=401,
            content={"error": "Invalid API key"}
        )

    # Check rate limit
    if valid_keys[api_key]["requests_today"] >= valid_keys[api_key]["rate_limit"]:
        return JSONResponse(
            status_code=429,
            content={"error": "Rate limit exceeded"}
        )

    # Increment usage
    valid_keys[api_key]["requests_today"] += 1

    # Continue to actual endpoint
    response = await call_next(request)
    return response
```

#### Why It Matters

**Security**:
- Prevents random people from spamming your API
- Can revoke access if user violates terms

**Rate Limiting**:
- Prevent abuse (no one can ask 1 million questions and bankrupt you with OpenAI costs)
- Fair usage (free tier: 100 requests/day, paid: unlimited)

**Analytics**:
- Know who's using your system
- Track usage per user
- Bill based on usage (if building SaaS)

**Access Control**:
- Different keys can have different permissions
- Admin keys can access `/metrics`, user keys cannot

---

### 5. Multi-Tenancy

**What it is**: Multiple users/organizations using the same system, but their data stays completely separate.

#### Analogy: Apartment Building

**Single-Tenant** (Everyone gets their own building):
- Marine Biology Lab gets their own RAG system
- History Department gets their own RAG system
- Each runs on separate servers (expensive!)
- Hard to maintain 100 separate deployments

**Multi-Tenant** (Everyone shares one building, but has private apartments):
- One RAG system
- Marine Biology Lab sees only their orca documents
- History Department sees only their Roman Empire documents
- Much cheaper, easier to maintain

#### How It Works

**1. Tag Data During Ingest**:
```python
# When chunking documents in Phase 3 pipeline
chunk = {
    "id": "orcas.md:::0",
    "text": "Orcas are apex predators...",
    "source": "orcas.md",
    "tenant_id": "marine_bio_lab"  # ← Add this!
}
```

**2. Filter During Retrieval**:
```python
def retrieve(question: str, tenant_id: str, k: int = 5):
    # Embed question
    q_vec = embed(question)

    # Search FAISS index
    distances, indices = index.search(q_vec, k * 3)  # Get extra results

    # Filter to only this tenant's chunks
    results = []
    for idx in indices[0]:
        chunk = chunks[idx]
        if chunk["tenant_id"] == tenant_id:
            results.append(chunk)
            if len(results) >= k:
                break

    return results
```

**3. Associate API Keys with Tenants**:
```python
api_keys = {
    "sk_marine_abc123": {
        "tenant_id": "marine_bio_lab",
        "name": "Marine Biology Lab"
    },
    "sk_history_xyz789": {
        "tenant_id": "history_dept",
        "name": "History Department"
    }
}

@app.post("/ask")
def ask_question(question: str, api_key: str = Header(alias="X-API-Key")):
    # Get tenant from API key
    tenant_id = api_keys[api_key]["tenant_id"]

    # Retrieve only this tenant's chunks
    chunks = retrieve(question, tenant_id=tenant_id)

    # ... rest of RAG logic ...
```

#### Why It Matters

**Business Model**:
- Build ONE RAG system, sell to MANY customers
- Each customer pays monthly subscription
- Much more profitable than selling custom solutions

**Cost Efficiency**:
- One server handles 100 tenants
- vs. 100 separate servers
- 10x cheaper infrastructure costs

**Maintenance**:
- Fix a bug once → all tenants benefit
- Deploy new feature once → all tenants get it
- vs. updating 100 separate deployments

**Example: SaaS Product**:
```
Your RAG Platform ($50/month per tenant)

Tenant A (Law Firm):   Search 10,000 legal docs
Tenant B (Hospital):   Search 50,000 medical records
Tenant C (University): Search 5,000 research papers

All use same API, same infrastructure, but data is isolated
```

---

### 6. CORS (Cross-Origin Resource Sharing)

**What it is**: Browser security that controls which websites can call your API.

#### The Problem

By default, browsers **block** requests from different domains:

```
Your web UI:  http://localhost:3000
Your API:     http://localhost:8000

Browser: "BLOCKED! Different ports = different origins. Could be an attack!"
```

#### Why This Security Exists

**Cross-Site Request Forgery (CSRF) Attack**:
```
1. You log into your bank: bank.com
2. You visit evil.com (without logging out)
3. evil.com has hidden JavaScript:
   fetch('bank.com/transfer', {
     method: 'POST',
     body: {to: 'hacker', amount: 10000}
   })
4. Without CORS, this would work! (because you're logged into bank.com)
```

CORS prevents this by requiring servers to **explicitly allow** which domains can call them.

#### The Solution: CORS Headers

**Server says**: "I allow requests from these origins"

```python
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",      # Local development
        "https://your-app.com"        # Production
    ],
    allow_credentials=True,
    allow_methods=["*"],              # GET, POST, etc.
    allow_headers=["*"],              # X-API-Key, Content-Type, etc.
)
```

**During Development**:
```python
# Allow all origins (DANGEROUS in production!)
allow_origins=["*"]
```

**In Production**:
```python
# Only allow your actual website
allow_origins=["https://your-rag-app.com"]
```

---

### 7. Redaction (Privacy & Security)

**What it is**: Automatically removing sensitive information before showing answers to users.

#### Why It's Needed

**Scenario**: Your documents contain:
- Email addresses: `john.doe@company.com`
- Phone numbers: `555-123-4567`
- API keys: `sk_abc123xyz789`
- Social Security Numbers: `123-45-6789`

**Problem**: RAG system might include these in answers:
```
User: "How do I contact the researcher?"
RAG: "Contact Dr. Smith at john.smith@lab.edu or call 555-123-4567"
```

**If this is public-facing**, you just leaked PII (Personally Identifiable Information)!

#### How Redaction Works

**1. Define Patterns (Regex)**:
```python
import re

REDACTION_PATTERNS = {
    "email": r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
    "phone": r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',
    "ssn": r'\b\d{3}-\d{2}-\d{4}\b',
    "api_key": r'\bsk_[a-zA-Z0-9]{32,}\b',
    "credit_card": r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b'
}
```

**2. Apply Before Returning Answer**:
```python
def redact_sensitive_info(text: str) -> str:
    """Remove PII from text."""
    for pattern_name, pattern in REDACTION_PATTERNS.items():
        text = re.sub(pattern, f"[{pattern_name.upper()} REDACTED]", text)
    return text

@app.post("/ask")
def ask_question(question: str):
    # ... RAG logic ...
    answer = generate_answer(question, chunks)

    # Redact before returning
    answer_safe = redact_sensitive_info(answer)

    return {"answer": answer_safe}
```

**3. Example Output**:
```
Before: "Contact Dr. Smith at john.smith@lab.edu or call 555-123-4567"
After:  "Contact Dr. Smith at [EMAIL REDACTED] or call [PHONE REDACTED]"
```

#### When to Use Redaction

**Required**:
- Healthcare (HIPAA compliance)
- Finance (PCI DSS for credit cards)
- Government (classified info)
- EU (GDPR for personal data)

**Good Practice**:
- Public-facing chatbots
- Multi-tenant systems (prevent data leaks)
- Demo systems (use fake data, but redact anyway)

**Optional**:
- Internal tools (trusted users)
- Research projects (anonymized data)

---

### 8. Observability (OpenTelemetry)

**What it is**: Tracking what's happening **inside** your application in real-time, like a car's dashboard.

#### The Three Pillars of Observability

**1. Logs** (What happened):
```
[2025-10-10 14:30:15] INFO: User abc123 asked question
[2025-10-10 14:30:16] INFO: Retrieved 5 chunks in 230ms
[2025-10-10 14:30:18] INFO: Generated answer in 1820ms
```

**2. Metrics** (Aggregated statistics):
```
requests_per_second: 45.2
average_latency_ms: 1234
error_rate: 0.02% (2 errors per 10,000 requests)
p95_latency_ms: 2100 (95% of requests finish under 2.1s)
```

**3. Traces** (Follow a single request through the system):
```
Request ID: req_abc123
├─ [230ms] retrieve()
│  ├─ [50ms] embed_question()
│  └─ [180ms] faiss_search()
├─ [1820ms] generate_answer()
│  ├─ [20ms] build_prompt()
│  └─ [1800ms] openai_api_call()
└─ [10ms] redact_answer()
Total: 2060ms
```

#### Why Observability Matters

**Without Observability**:
```
User: "The app is slow!"
You: "Umm... let me check... maybe... it could be... 🤷"
```

**With Observability**:
```
User: "The app is slow!"
You: *checks dashboard* "I see request req_abc123 took 8 seconds.
     The trace shows OpenAI API took 7.8s. They're having an outage."
```

#### OpenTelemetry: The Standard

**What it is**: An open-source framework for collecting telemetry data.

**Why use it**:
- **Vendor-neutral**: Works with Datadog, New Relic, Prometheus, Grafana, etc.
- **Automatic instrumentation**: Tracks FastAPI, databases, HTTP calls automatically
- **Industry-standard**: Used by Google, Microsoft, AWS

**Example: Auto-Instrumentation**:
```python
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

app = FastAPI()

# This one line adds tracing to ALL endpoints!
FastAPIInstrumentor.instrument_app(app)
```

**What you get automatically**:
- Request duration for each endpoint
- Error rates
- HTTP status code distribution
- Database query times (if using a database)

#### Custom Spans (Detailed Tracking)

**Track specific parts of your code**:
```python
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

@app.post("/ask")
def ask_question(question: str):
    with tracer.start_as_current_span("retrieve_chunks") as span:
        chunks = retrieve(question)
        span.set_attribute("num_chunks", len(chunks))
        span.set_attribute("similarity_mean", np.mean([c["similarity"] for c in chunks]))

    with tracer.start_as_current_span("generate_answer") as span:
        answer = generate_answer(question, chunks)
        span.set_attribute("answer_length", len(answer))

    return {"answer": answer}
```

**Trace output**:
```
ask_question [2034ms]
├─ retrieve_chunks [234ms]
│  └─ Attributes: {num_chunks: 5, similarity_mean: 0.82}
└─ generate_answer [1800ms]
   └─ Attributes: {answer_length: 342}
```

#### Alerting Based on Metrics

**Set up alerts**:
```python
# Pseudocode for alerting
if metrics["error_rate"] > 0.05:  # 5% errors
    send_slack_message("🚨 Error rate is 5%! Check the logs!")

if metrics["p95_latency_ms"] > 3000:  # 95th percentile > 3s
    send_email("Latency is degraded. Investigate OpenAI API status.")

if metrics["cost_per_hour"] > 50:  # Spending too much
    send_alert("Cost spike detected! Someone might be abusing the API.")
```

---

## Implementation Components

### Setup: Project Structure

**Before creating any files**, set up your project structure:

```bash
# Create directories
mkdir -p apps/api apps/web scripts/metrics eval
touch apps/__init__.py apps/api/__init__.py
```

**Final structure**:
```
gauntlet-prep/
├── apps/
│   ├── __init__.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app
│   │   ├── routes.py            # API endpoints
│   │   ├── auth.py              # API key validation
│   │   ├── middleware.py        # CORS, logging, etc.
│   │   └── state.py             # Shared global state
│   └── web/
│       ├── index.html           # Main page
│       ├── app.js               # Frontend logic
│       └── styles.css           # UI styling
├── scripts/
│   └── metrics/
│       └── request_tracker.py   # From Phase 4
├── data/
│   ├── api_keys.json            # API key storage
│   ├── processed/
│   │   └── chunks.jsonl
│   └── metrics/
│       └── queries.jsonl
├── faiss.index
├── .env                         # API keys
└── requirements-api.txt         # Dependencies
```

---

## Implementation Notes: Key Bug Fixes

During implementation, several critical issues were discovered and fixed:

### 1. **Circular Import Issue** → Fixed with `state.py`
**Problem**: `main.py` and `routes.py` needed to share global state (index, chunks, etc.), but importing from each other caused circular import errors.

**Solution**: Created `apps/api/state.py` as a separate module to hold shared state. Both `main.py` and `routes.py` import from this module.

### 2. **CORS Preflight Failures** → Fixed in `middleware.py`
**Problem**: Browser sends OPTIONS requests (CORS preflight) before POST requests. These were being rejected due to missing API keys.

**Solution**: Added check in `validate_api_key` middleware to skip validation for OPTIONS requests:
```python
if request.method == "OPTIONS":
    return await call_next(request)
```

### 3. **Development CORS Configuration** → Simplified in `main.py`
**Problem**: Hardcoding specific origins (`localhost:3000`, `127.0.0.1:8000`, etc.) caused CORS errors when frontend URLs varied.

**Solution**: For development, use `allow_origins=["*"]` with clear comment about changing for production.

### 4. **Test Client Lifespan** → Fixed in `test_api.py`
**Problem**: Tests failed because FAISS index wasn't loaded (lifespan events not triggered).

**Solution**: Use pytest fixture with context manager:
```python
@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
```

### 5. **Metrics Time Window** → Adjusted in tests
**Problem**: Tests using 1-hour metrics window missed test data from previous runs.

**Solution**: Changed to 24-hour window in tests for better coverage.

### 6. **localhost vs 127.0.0.1** → Use 127.0.0.1
**Problem**: Some systems have DNS issues with `localhost` resolution or IPv6 conflicts.

**Solution**: Use `http://127.0.0.1:8000` instead of `http://localhost:8000` in the frontend for more reliable connections.

---

### Component 0: Shared State Module

**File**: `apps/api/state.py`

**Purpose**: Holds global state shared between `main.py` and `routes.py` to avoid circular imports.

**Key Code**:

```python
"""
Shared global state for the RAG API.

This module holds the global state that needs to be shared
between main.py and routes.py to avoid circular imports.
"""

# Global state (initialized at startup)
index = None
chunks = None
openai_client = None
metrics_tracker = None
```

**Why this is needed**:
- `main.py` initializes the state during startup
- `routes.py` needs access to the state to handle requests
- Direct imports between them would cause circular import errors
- This separate module acts as a shared data store

---

### Component 1: FastAPI Application Core

**File**: `apps/api/main.py`

**Purpose**: The main FastAPI server that ties everything together.

**Dependencies** (`requirements-api.txt`):
```txt
fastapi>=0.104.0
uvicorn[standard]>=0.24.0
pydantic>=2.4.0
python-dotenv>=1.0.0
opentelemetry-api>=1.20.0
opentelemetry-sdk>=1.20.0
opentelemetry-instrumentation-fastapi>=0.41b0
```

**Install**:
```bash
pip install -r requirements-api.txt
```

**Key Code**:

```python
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

# IMPORTANT: For production, restrict origins:
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=[
#         "http://localhost:3000",      # React dev server
#         "https://your-rag-app.com"    # Production domain
#     ],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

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
```

**Key Features**:
- ✅ **Lifespan events**: Load index once at startup (not per request)
- ✅ **CORS configured**: Web UI can call API
- ✅ **Middleware**: Logging and auth applied to all routes
- ✅ **Health check**: `/health` to verify server is running

---

### Component 2: API Routes (Endpoints)

**File**: `apps/api/routes.py`

**Purpose**: Define the API endpoints (`/ask`, `/metrics`, etc.)

**Key Code**:

```python
"""
API routes for RAG system.
"""

import time
from typing import Optional, Literal
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

# Import shared state
from apps.api import state

# Import your RAG functions
from rag_simple_instrumented import retrieve, generate_answer

router = APIRouter()


# Request/Response schemas (Pydantic models)
class AskRequest(BaseModel):
    """Request schema for /ask endpoint."""
    question: str = Field(..., min_length=1, max_length=1000, description="The question to ask")
    mode: Literal["vector", "graph"] = Field(default="vector", description="Retrieval mode")
    k: int = Field(default=5, ge=1, le=20, description="Number of chunks to retrieve")


class Citation(BaseModel):
    """A single citation."""
    source: str
    text: str
    similarity: float


class AskResponse(BaseModel):
    """Response schema for /ask endpoint."""
    answer: str
    citations: list[Citation]
    metrics: dict
    mode: str


class MetricsResponse(BaseModel):
    """Response schema for /metrics endpoint."""
    period_hours: int
    total_queries: int
    avg_latency_ms: float
    p95_latency_ms: float
    total_cost_usd: float
    avg_cost_per_query: float
    deflection_rate: float
    zero_hit_rate: float
    avg_similarity: float
    mode_breakdown: dict


# Endpoints
@router.post("/ask", response_model=AskResponse)
async def ask_question(
    request: AskRequest,
    x_api_key: str = Header(alias="X-API-Key")
):
    """
    Ask a question using RAG.

    **Example request**:
    ```json
    {
      "question": "What do orcas eat?",
      "mode": "vector",
      "k": 5
    }
    ```

    **Example response**:
    ```json
    {
      "answer": "Orcas primarily hunt Chinook salmon...",
      "citations": [
        {"source": "orcas.md", "text": "...", "similarity": 0.89}
      ],
      "metrics": {"latency_ms": 1234, "cost": 0.0043},
      "mode": "vector"
    }
    ```
    """
    start_time = time.time()

    try:
        # Validate mode
        if request.mode == "graph":
            # TODO: Implement GraphRAG retrieval (Phase 2)
            raise HTTPException(
                status_code=501,
                detail="Graph mode not implemented yet. Use mode='vector'."
            )

        # Retrieve chunks
        retrieved, retrieval_ms = retrieve(
            request.question,
            state.index,
            state.chunks,
            state.openai_client,
            k=request.k
        )

        if not retrieved:
            raise HTTPException(
                status_code=404,
                detail="No relevant documents found for this question."
            )

        # Generate answer
        answer, prompt_tokens, completion_tokens, generation_ms, ttft_ms = generate_answer(
            request.question,
            retrieved,
            state.openai_client
        )

        total_ms = (time.time() - start_time) * 1000

        # Track metrics
        query_metrics = state.metrics_tracker.track_query(
            question=request.question,
            answer=answer,
            retrieved_chunks=retrieved,
            mode=request.mode,
            model="gpt-4o-mini",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=total_ms,
            ttft_ms=ttft_ms,
            metadata={
                "retrieval_ms": round(retrieval_ms, 2),
                "generation_ms": round(generation_ms, 2),
                "api_key": x_api_key[:10] + "..."  # Partial key for tracking
            }
        )

        # Format citations
        citations = [
            Citation(
                source=chunk["source"],
                text=chunk["text"][:200] + "..." if len(chunk["text"]) > 200 else chunk["text"],
                similarity=chunk["similarity"]
            )
            for chunk in retrieved
        ]

        return AskResponse(
            answer=answer,
            citations=citations,
            metrics={
                "latency_ms": round(total_ms, 2),
                "retrieval_ms": round(retrieval_ms, 2),
                "generation_ms": round(generation_ms, 2),
                "ttft_ms": round(ttft_ms, 2) if ttft_ms else None,
                "cost_usd": query_metrics["total_cost_usd"],
                "tokens": {
                    "prompt": prompt_tokens,
                    "completion": completion_tokens,
                    "total": prompt_tokens + completion_tokens
                },
                "similarity": {
                    "mean": query_metrics["similarity_mean"],
                    "min": query_metrics["similarity_min"],
                    "max": query_metrics["similarity_max"]
                },
                "unique_sources": query_metrics["unique_sources"]
            },
            mode=request.mode
        )

    except HTTPException:
        raise  # Re-raise HTTP exceptions
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics(
    hours: int = 24,
    x_api_key: str = Header(alias="X-API-Key")
):
    """
    Get aggregated metrics for the last N hours.

    **Example request**:
    ```
    GET /metrics?hours=24
    X-API-Key: sk_abc123...
    ```

    **Example response**:
    ```json
    {
      "period_hours": 24,
      "total_queries": 342,
      "avg_latency_ms": 1234.5,
      "total_cost_usd": 1.47,
      ...
    }
    ```
    """
    try:
        summary = state.metrics_tracker.get_summary(hours=hours)

        if "error" in summary:
            raise HTTPException(
                status_code=404,
                detail=summary["error"]
            )

        return MetricsResponse(**summary)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch metrics: {str(e)}"
        )


@router.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "message": "RAG API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "ask": "POST /ask",
            "metrics": "GET /metrics",
            "health": "GET /health"
        }
    }
```

**Key Features**:
- ✅ **Type-safe**: Pydantic models validate request/response data
- ✅ **Auto-docs**: FastAPI generates interactive docs at `/docs`
- ✅ **Error handling**: Graceful failures with proper HTTP status codes
- ✅ **Metrics integration**: Uses Phase 4's tracking automatically

---

### Component 3: Authentication Middleware

**File**: `apps/api/auth.py`

**Purpose**: Validate API keys on every request.

**Key Code**:

```python
"""
API key authentication.
"""

import os
import json
from pathlib import Path
from typing import Optional

# API keys storage
API_KEYS_FILE = "data/api_keys.json"


def load_api_keys() -> dict:
    """Load API keys from file."""
    if not Path(API_KEYS_FILE).exists():
        # Create default key for development
        default_keys = {
            "sk_dev_12345": {
                "name": "Development Key",
                "tenant_id": "default",
                "rate_limit": 1000,
                "created": "2025-01-01T00:00:00Z"
            }
        }

        # Create directory if needed
        Path(API_KEYS_FILE).parent.mkdir(parents=True, exist_ok=True)

        with open(API_KEYS_FILE, 'w') as f:
            json.dump(default_keys, f, indent=2)

        print(f"✅ Created default API key: sk_dev_12345")
        return default_keys

    with open(API_KEYS_FILE, 'r') as f:
        return json.load(f)


def validate_key(api_key: str) -> Optional[dict]:
    """
    Validate API key and return key info.

    Args:
        api_key: The API key to validate

    Returns:
        Key info dict if valid, None if invalid
    """
    keys = load_api_keys()
    return keys.get(api_key)


def generate_api_key(name: str, tenant_id: str = "default") -> str:
    """
    Generate a new API key.

    Args:
        name: Descriptive name for the key
        tenant_id: Tenant identifier for multi-tenancy

    Returns:
        Generated API key
    """
    import secrets
    from datetime import datetime

    api_key = f"sk_{secrets.token_urlsafe(32)}"

    keys = load_api_keys()
    keys[api_key] = {
        "name": name,
        "tenant_id": tenant_id,
        "rate_limit": 1000,
        "created": datetime.utcnow().isoformat() + "Z"
    }

    with open(API_KEYS_FILE, 'w') as f:
        json.dump(keys, f, indent=2)

    return api_key


# CLI for key management
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python apps/api/auth.py generate <name> [tenant_id]")
        print("  python apps/api/auth.py list")
        sys.exit(1)

    command = sys.argv[1]

    if command == "generate":
        name = sys.argv[2] if len(sys.argv) > 2 else "Unnamed Key"
        tenant_id = sys.argv[3] if len(sys.argv) > 3 else "default"
        key = generate_api_key(name, tenant_id)
        print(f"✅ Generated API key: {key}")
        print(f"   Name: {name}")
        print(f"   Tenant: {tenant_id}")

    elif command == "list":
        keys = load_api_keys()
        print(f"\n📋 API Keys ({len(keys)} total):\n")
        for key, info in keys.items():
            print(f"  {key}")
            print(f"    Name:      {info['name']}")
            print(f"    Tenant:    {info['tenant_id']}")
            print(f"    Created:   {info['created']}")
            print(f"    Limit:     {info['rate_limit']} req/day")
            print()

    else:
        print(f"Unknown command: {command}")
        sys.exit(1)
```

**Usage**:
```bash
# List existing keys
python apps/api/auth.py list

# Generate new key
python apps/api/auth.py generate "Production API" tenant_xyz

# Output:
# ✅ Generated API key: sk_a3f5b8c9d2e1f4a7b6c9e8d7f6a5b4c3
```

---

### Component 4: Request Middleware

**File**: `apps/api/middleware.py`

**Purpose**: Log requests, validate API keys, handle errors.

**Key Code**:

```python
"""
Custom middleware for FastAPI.
"""

import time
from fastapi import Request
from fastapi.responses import JSONResponse
from apps.api.auth import validate_key


async def log_requests(request: Request, call_next):
    """
    Log all incoming requests.

    This middleware runs for EVERY request and logs:
    - Request method and path
    - Processing time
    - Response status code
    """
    start_time = time.time()

    # Log request
    print(f"→ {request.method} {request.url.path}")

    # Process request
    response = await call_next(request)

    # Log response
    duration_ms = (time.time() - start_time) * 1000
    print(f"← {response.status_code} ({duration_ms:.0f}ms)")

    # Add custom header
    response.headers["X-Process-Time"] = f"{duration_ms:.2f}ms"

    return response


async def validate_api_key(request: Request, call_next):
    """
    Validate API key for protected endpoints.

    Skips validation for:
    - /health (public)
    - /docs (public)
    - /openapi.json (public)
    - OPTIONS requests (CORS preflight)
    """
    # Skip validation for CORS preflight requests
    if request.method == "OPTIONS":
        return await call_next(request)

    # Public endpoints (no auth required)
    public_paths = ["/health", "/docs", "/openapi.json", "/"]

    if request.url.path in public_paths:
        return await call_next(request)

    # Extract API key from header
    api_key = request.headers.get("X-API-Key")

    if not api_key:
        return JSONResponse(
            status_code=401,
            content={
                "error": "Missing API key",
                "message": "Include 'X-API-Key' header in your request"
            }
        )

    # Validate key
    key_info = validate_key(api_key)

    if not key_info:
        return JSONResponse(
            status_code=401,
            content={
                "error": "Invalid API key",
                "message": "The provided API key is not valid"
            }
        )

    # Attach key info to request state (accessible in endpoints)
    request.state.api_key_info = key_info

    # TODO: Implement rate limiting here
    # if key_info["requests_today"] >= key_info["rate_limit"]:
    #     return JSONResponse(status_code=429, content={"error": "Rate limit exceeded"})

    # Continue to endpoint
    response = await call_next(request)
    return response
```

**How it works**:
```
1. Request arrives
   ↓
2. log_requests middleware: Start timer
   ↓
3. validate_api_key middleware: Check API key
   ↓ (if valid)
4. Actual endpoint (/ask, /metrics)
   ↓
5. validate_api_key: Attach tenant info
   ↓
6. log_requests: Log duration
   ↓
7. Response sent to client
```

---

### Component 5: Web UI (Frontend)

**File**: `apps/web/index.html`

**Purpose**: Simple, clean web interface for asking questions.

**Key Code**:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>RAG Assistant</title>
    <link rel="stylesheet" href="styles.css">
</head>
<body>
    <div class="container">
        <!-- Header -->
        <header>
            <h1>🐋 Orca Knowledge Assistant</h1>
            <p>Ask questions about orcas using our RAG system</p>
        </header>

        <!-- Main content -->
        <main>
            <!-- Question input -->
            <section class="question-section">
                <label for="question">Your Question:</label>
                <textarea
                    id="question"
                    placeholder="What do orcas eat?"
                    rows="3"
                ></textarea>

                <!-- Mode toggle -->
                <div class="mode-selector">
                    <label>
                        <input type="radio" name="mode" value="vector" checked>
                        Vector Search
                    </label>
                    <label>
                        <input type="radio" name="mode" value="graph">
                        Graph Search
                    </label>
                </div>

                <!-- Submit button -->
                <button id="ask-btn" onclick="askQuestion()">
                    Ask Question
                </button>
            </section>

            <!-- Loading indicator -->
            <div id="loading" class="loading hidden">
                <div class="spinner"></div>
                <p>Thinking...</p>
            </div>

            <!-- Answer section -->
            <section id="answer-section" class="answer-section hidden">
                <h2>Answer</h2>
                <div id="answer" class="answer"></div>

                <!-- Citations -->
                <details class="citations">
                    <summary>Citations (<span id="citation-count">0</span>)</summary>
                    <div id="citations-list"></div>
                </details>

                <!-- Metrics -->
                <details class="metrics">
                    <summary>📊 Metrics</summary>
                    <div id="metrics-display"></div>
                </details>
            </section>
        </main>

        <!-- Sidebar (optional - metrics summary) -->
        <aside class="sidebar">
            <h3>Session Stats</h3>
            <div id="session-stats">
                <p>Queries: <strong id="query-count">0</strong></p>
                <p>Avg Latency: <strong id="avg-latency">-</strong></p>
                <p>Total Cost: <strong id="total-cost">$0.00</strong></p>
            </div>
        </aside>
    </div>

    <script src="app.js?v=2"></script>
</body>
</html>
```

**File**: `apps/web/app.js`

```javascript
/**
 * Frontend logic for RAG web UI
 */

// Configuration
const API_BASE_URL = "http://127.0.0.1:8000";
const API_KEY = "sk_dev_12345";  // From auth.py default key

// Session state
let sessionStats = {
    queryCount: 0,
    totalLatency: 0,
    totalCost: 0
};

/**
 * Ask a question using the RAG API
 */
async function askQuestion() {
    const questionInput = document.getElementById("question");
    const question = questionInput.value.trim();

    if (!question) {
        alert("Please enter a question");
        return;
    }

    // Get selected mode
    const mode = document.querySelector('input[name="mode"]:checked').value;

    // Show loading, hide previous answer
    document.getElementById("loading").classList.remove("hidden");
    document.getElementById("answer-section").classList.add("hidden");
    document.getElementById("ask-btn").disabled = true;

    try {
        // Call API
        const response = await fetch(`${API_BASE_URL}/ask`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-API-Key": API_KEY
            },
            body: JSON.stringify({
                question: question,
                mode: mode,
                k: 5
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "API request failed");
        }

        const data = await response.json();

        // Display answer
        displayAnswer(data);

        // Update session stats
        updateSessionStats(data.metrics);

    } catch (error) {
        alert(`Error: ${error.message}`);
        console.error(error);
    } finally {
        // Hide loading, re-enable button
        document.getElementById("loading").classList.add("hidden");
        document.getElementById("ask-btn").disabled = false;
    }
}

/**
 * Display the answer and citations
 */
function displayAnswer(data) {
    // Show answer section
    const answerSection = document.getElementById("answer-section");
    answerSection.classList.remove("hidden");

    // Set answer text
    document.getElementById("answer").innerText = data.answer;

    // Display citations
    const citationsList = document.getElementById("citations-list");
    citationsList.innerHTML = "";

    data.citations.forEach((citation, index) => {
        const citationDiv = document.createElement("div");
        citationDiv.className = "citation";
        citationDiv.innerHTML = `
            <strong>[${index + 1}] ${citation.source}</strong>
            <span class="similarity">Similarity: ${citation.similarity.toFixed(3)}</span>
            <p>${citation.text}</p>
        `;
        citationsList.appendChild(citationDiv);
    });

    document.getElementById("citation-count").innerText = data.citations.length;

    // Display metrics
    const metricsDisplay = document.getElementById("metrics-display");
    metricsDisplay.innerHTML = `
        <table>
            <tr>
                <td>Total Latency:</td>
                <td><strong>${data.metrics.latency_ms.toFixed(0)}ms</strong></td>
            </tr>
            <tr>
                <td>Retrieval:</td>
                <td>${data.metrics.retrieval_ms.toFixed(0)}ms</td>
            </tr>
            <tr>
                <td>Generation:</td>
                <td>${data.metrics.generation_ms.toFixed(0)}ms</td>
            </tr>
            <tr>
                <td>Cost:</td>
                <td><strong>$${data.metrics.cost_usd.toFixed(4)}</strong></td>
            </tr>
            <tr>
                <td>Tokens:</td>
                <td>${data.metrics.tokens.prompt} + ${data.metrics.tokens.completion} = ${data.metrics.tokens.total}</td>
            </tr>
            <tr>
                <td>Similarity (avg):</td>
                <td>${data.metrics.similarity.mean.toFixed(3)}</td>
            </tr>
            <tr>
                <td>Unique Sources:</td>
                <td>${data.metrics.unique_sources}</td>
            </tr>
        </table>
    `;
}

/**
 * Update session statistics in sidebar
 */
function updateSessionStats(metrics) {
    sessionStats.queryCount++;
    sessionStats.totalLatency += metrics.latency_ms;
    sessionStats.totalCost += metrics.cost_usd;

    document.getElementById("query-count").innerText = sessionStats.queryCount;

    const avgLatency = sessionStats.totalLatency / sessionStats.queryCount;
    document.getElementById("avg-latency").innerText = `${avgLatency.toFixed(0)}ms`;

    document.getElementById("total-cost").innerText = `$${sessionStats.totalCost.toFixed(4)}`;
}

/**
 * Allow Enter key to submit (Shift+Enter for new line)
 */
document.getElementById("question").addEventListener("keydown", function(e) {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        askQuestion();
    }
});
```

**File**: `apps/web/styles.css`

```css
/**
 * Styles for RAG web UI
 */

/* Reset and base styles */
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    min-height: 100vh;
    padding: 20px;
    color: #333;
}

.container {
    max-width: 1200px;
    margin: 0 auto;
    display: grid;
    grid-template-columns: 1fr 300px;
    gap: 20px;
}

/* Header */
header {
    grid-column: 1 / -1;
    background: white;
    padding: 30px;
    border-radius: 12px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    text-align: center;
}

header h1 {
    font-size: 2.5rem;
    margin-bottom: 10px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

header p {
    color: #666;
    font-size: 1.1rem;
}

/* Main content */
main {
    background: white;
    padding: 30px;
    border-radius: 12px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}

/* Question section */
.question-section {
    margin-bottom: 30px;
}

.question-section label {
    display: block;
    font-weight: 600;
    margin-bottom: 10px;
    color: #555;
}

#question {
    width: 100%;
    padding: 15px;
    border: 2px solid #e0e0e0;
    border-radius: 8px;
    font-size: 1rem;
    font-family: inherit;
    resize: vertical;
    transition: border-color 0.3s;
}

#question:focus {
    outline: none;
    border-color: #667eea;
}

/* Mode selector */
.mode-selector {
    display: flex;
    gap: 20px;
    margin: 15px 0;
}

.mode-selector label {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
    font-weight: normal;
}

.mode-selector input[type="radio"] {
    cursor: pointer;
}

/* Submit button */
#ask-btn {
    width: 100%;
    padding: 15px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border: none;
    border-radius: 8px;
    font-size: 1.1rem;
    font-weight: 600;
    cursor: pointer;
    transition: transform 0.2s, box-shadow 0.2s;
}

#ask-btn:hover:not(:disabled) {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

#ask-btn:disabled {
    opacity: 0.6;
    cursor: not-allowed;
}

/* Loading indicator */
.loading {
    text-align: center;
    padding: 40px;
}

.spinner {
    width: 50px;
    height: 50px;
    border: 4px solid #f3f3f3;
    border-top: 4px solid #667eea;
    border-radius: 50%;
    margin: 0 auto 20px;
    animation: spin 1s linear infinite;
}

@keyframes spin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
}

.hidden {
    display: none !important;
}

/* Answer section */
.answer-section {
    margin-top: 30px;
}

.answer-section h2 {
    color: #667eea;
    margin-bottom: 15px;
}

.answer {
    background: #f9f9f9;
    padding: 20px;
    border-radius: 8px;
    line-height: 1.8;
    margin-bottom: 20px;
    border-left: 4px solid #667eea;
}

/* Citations */
.citations, .metrics {
    margin-top: 20px;
    border: 1px solid #e0e0e0;
    border-radius: 8px;
    overflow: hidden;
}

.citations summary, .metrics summary {
    padding: 15px;
    background: #f5f5f5;
    cursor: pointer;
    font-weight: 600;
    transition: background 0.3s;
}

.citations summary:hover, .metrics summary:hover {
    background: #ececec;
}

#citations-list {
    padding: 15px;
}

.citation {
    padding: 15px;
    margin-bottom: 15px;
    background: #f9f9f9;
    border-radius: 6px;
    border-left: 3px solid #764ba2;
}

.citation strong {
    color: #764ba2;
    display: block;
    margin-bottom: 5px;
}

.similarity {
    float: right;
    background: #667eea;
    color: white;
    padding: 3px 10px;
    border-radius: 12px;
    font-size: 0.85rem;
}

.citation p {
    margin-top: 10px;
    color: #666;
    font-size: 0.95rem;
}

/* Metrics table */
#metrics-display table {
    width: 100%;
    padding: 15px;
}

#metrics-display td {
    padding: 8px;
    border-bottom: 1px solid #f0f0f0;
}

#metrics-display td:first-child {
    color: #666;
    width: 40%;
}

#metrics-display td:last-child {
    text-align: right;
}

/* Sidebar */
.sidebar {
    background: white;
    padding: 20px;
    border-radius: 12px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    height: fit-content;
    position: sticky;
    top: 20px;
}

.sidebar h3 {
    color: #667eea;
    margin-bottom: 15px;
    padding-bottom: 10px;
    border-bottom: 2px solid #f0f0f0;
}

#session-stats p {
    display: flex;
    justify-content: space-between;
    margin-bottom: 12px;
    color: #666;
}

#session-stats strong {
    color: #333;
    font-size: 1.1rem;
}

/* Responsive design */
@media (max-width: 768px) {
    .container {
        grid-template-columns: 1fr;
    }

    .sidebar {
        position: static;
        order: -1;
    }

    header h1 {
        font-size: 2rem;
    }
}
```

---

## Testing Strategy

### Manual Testing Checklist

**1. Start the API server**:
```bash
# Terminal 1
cd gauntlet-prep
uvicorn apps.api.main:app --reload

# Should see:
# 🚀 Starting up RAG API server...
# 📚 Loading index and chunks...
# ✓ Loaded 127 vectors and 127 chunks
# ✅ Server ready!
# INFO: Uvicorn running on http://127.0.0.1:8000
```

**2. Test health endpoint**:
```bash
curl http://localhost:8000/health

# Expected output:
# {"status":"healthy","index_loaded":true,"chunks_count":127}
```

**3. Test API docs**:
- Visit http://localhost:8000/docs
- Should see interactive Swagger UI
- Try "Try it out" on `/ask` endpoint

**4. Test /ask endpoint**:
```bash
curl -X POST "http://localhost:8000/ask" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: sk_dev_12345" \
  -d '{
    "question": "What do orcas eat?",
    "mode": "vector",
    "k": 5
  }'

# Expected: JSON response with answer, citations, metrics
```

**5. Test authentication**:
```bash
# Without API key (should fail)
curl -X POST "http://localhost:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"question": "Test"}'

# Expected: {"error":"Missing API key"}

# With invalid key (should fail)
curl -X POST "http://localhost:8000/ask" \
  -H "X-API-Key: invalid_key" \
  -d '{"question": "Test"}'

# Expected: {"error":"Invalid API key"}
```

**6. Test web UI**:
```bash
# Terminal 2 - serve static files
cd apps/web
python -m http.server 3000

# Visit: http://localhost:3000
# Try asking questions through the UI
```

**7. Test metrics endpoint**:
```bash
curl "http://localhost:8000/metrics?hours=24" \
  -H "X-API-Key: sk_dev_12345"

# Expected: Aggregated metrics JSON
```

---

### Integration Tests

**File**: `tests/test_api.py`

```python
"""
Integration tests for API endpoints.
"""

import pytest
from fastapi.testclient import TestClient
from apps.api.main import app


@pytest.fixture
def client():
    """Create a TestClient with lifespan events enabled."""
    with TestClient(app) as c:
        yield c


def test_health_endpoint(client):
    """Health endpoint should work without auth."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_ask_without_api_key(client):
    """Request without API key should fail."""
    response = client.post("/ask", json={
        "question": "What do orcas eat?",
        "mode": "vector"
    })
    assert response.status_code == 401
    assert "Missing API key" in response.json()["error"]


def test_ask_with_invalid_api_key(client):
    """Request with invalid API key should fail."""
    response = client.post(
        "/ask",
        json={"question": "Test", "mode": "vector"},
        headers={"X-API-Key": "invalid_key"}
    )
    assert response.status_code == 401
    assert "Invalid API key" in response.json()["error"]


def test_ask_with_valid_api_key(client):
    """Valid request should return answer."""
    response = client.post(
        "/ask",
        json={
            "question": "What do orcas eat?",
            "mode": "vector",
            "k": 5
        },
        headers={"X-API-Key": "sk_dev_12345"}
    )

    assert response.status_code == 200
    data = response.json()

    # Check response structure
    assert "answer" in data
    assert "citations" in data
    assert "metrics" in data
    assert "mode" in data

    # Check types
    assert isinstance(data["answer"], str)
    assert isinstance(data["citations"], list)
    assert len(data["citations"]) > 0

    # Check metrics
    assert "latency_ms" in data["metrics"]
    assert "cost_usd" in data["metrics"]
    assert data["metrics"]["latency_ms"] > 0


def test_ask_with_empty_question(client):
    """Empty question should fail validation."""
    response = client.post(
        "/ask",
        json={"question": "", "mode": "vector"},
        headers={"X-API-Key": "sk_dev_12345"}
    )
    assert response.status_code == 422  # Validation error


def test_metrics_endpoint(client):
    """Metrics endpoint should return aggregated stats."""
    # First, ask a question to generate metrics
    client.post(
        "/ask",
        json={"question": "Test", "mode": "vector"},
        headers={"X-API-Key": "sk_dev_12345"}
    )

    # Then fetch metrics (use 24 hours to capture test metrics across runs)
    response = client.get(
        "/metrics?hours=24",
        headers={"X-API-Key": "sk_dev_12345"}
    )

    assert response.status_code == 200
    data = response.json()

    assert "total_queries" in data
    assert data["total_queries"] > 0
```

**Run tests**:
```bash
pytest tests/test_api.py -v
```

---

## Success Criteria

### Functional Requirements
- [ ] API server starts successfully and loads FAISS index
- [ ] `/health` endpoint returns status
- [ ] `/ask` endpoint accepts questions and returns answers
- [ ] `/ask` endpoint validates API keys
- [ ] `/ask` endpoint returns citations and metrics
- [ ] `/metrics` endpoint returns aggregated statistics
- [ ] Web UI displays question input and submit button
- [ ] Web UI calls API and displays answers
- [ ] Web UI shows citations and metrics
- [ ] CORS allows web UI to call API
- [ ] Invalid API keys are rejected
- [ ] Interactive API docs available at `/docs`

### Performance Requirements
- [ ] API responds to /ask in <3 seconds (p95)
- [ ] API can handle 10 concurrent requests
- [ ] Web UI loads in <2 seconds
- [ ] Metrics tracking adds <50ms overhead

### Security Requirements
- [ ] API keys required for protected endpoints
- [ ] Invalid keys return 401 Unauthorized
- [ ] CORS restricts origins (not wildcard in production)
- [ ] Sensitive data (API keys) not logged in plaintext
- [ ] Error messages don't leak internal details

### User Experience Requirements
- [ ] Web UI is responsive (mobile-friendly)
- [ ] Loading indicators shown during API calls
- [ ] Error messages are user-friendly
- [ ] Citations are collapsible/expandable
- [ ] Metrics displayed in readable format

---

## Directory Structure After Implementation

```
gauntlet-prep/
├── apps/
│   ├── __init__.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app ✓
│   │   ├── routes.py            # API endpoints ✓
│   │   ├── auth.py              # API key management ✓
│   │   ├── middleware.py        # Request logging, auth ✓
│   │   └── state.py             # Shared global state ✓
│   └── web/
│       ├── index.html           # Web UI ✓
│       ├── app.js               # Frontend logic ✓
│       └── styles.css           # UI styling ✓
├── scripts/
│   ├── metrics/
│   │   └── request_tracker.py   # Phase 4
│   └── pipeline/
│       └── ...                   # Phase 3
├── data/
│   ├── api_keys.json            # API key storage ✓
│   ├── processed/
│   │   └── chunks.jsonl
│   └── metrics/
│       └── queries.jsonl
├── tests/
│   └── test_api.py              # API integration tests ✓
├── faiss.index
├── .env
├── requirements-api.txt         # API dependencies ✓
└── Phase5_Enterprise_Integration_Plan.md  # This document ✓
```

---

## Usage Examples

### Example 1: Start Development Server

```bash
# Terminal 1: Start API server
cd gauntlet-prep
source venv/bin/activate  # or: venv\Scripts\activate on Windows
uvicorn apps.api.main:app --reload --port 8000

# Terminal 2: Start web UI
cd apps/web
python -m http.server 3000

# Visit: http://localhost:3000
```

### Example 2: Generate API Keys

```bash
# List existing keys
python apps/api/auth.py list

# Generate key for a new tenant
python apps/api/auth.py generate "Marine Biology Lab" marine_bio_lab

# Output:
# ✅ Generated API key: sk_a3f5b8c9d2e1f4a7b6c9e8d7f6a5b4c3
#    Name: Marine Biology Lab
#    Tenant: marine_bio_lab
```

### Example 3: Call API from Python

```python
import requests

API_URL = "http://localhost:8000"
API_KEY = "sk_dev_12345"

response = requests.post(
    f"{API_URL}/ask",
    json={
        "question": "What do orcas eat?",
        "mode": "vector",
        "k": 5
    },
    headers={"X-API-Key": API_KEY}
)

data = response.json()
print(f"Answer: {data['answer']}")
print(f"Cost: ${data['metrics']['cost_usd']}")
print(f"Latency: {data['metrics']['latency_ms']}ms")
```

### Example 4: Call API from JavaScript (Frontend)

```javascript
async function askQuestion(question) {
    const response = await fetch("http://127.0.0.1:8000/ask", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-API-Key": "sk_dev_12345"
        },
        body: JSON.stringify({
            question: question,
            mode: "vector",
            k: 5
        })
    });

    const data = await response.json();
    console.log("Answer:", data.answer);
    return data;
}
```

### Example 5: Deploy to Production (Heroku)

```bash
# 1. Create Procfile
echo "web: uvicorn apps.api.main:app --host 0.0.0.0 --port \$PORT" > Procfile

# 2. Create runtime.txt
echo "python-3.11" > runtime.txt

# 3. Deploy to Heroku
heroku create your-rag-app
git push heroku main

# 4. Set environment variables
heroku config:set OPENAI_API_KEY=your_key

# 5. Visit your app
heroku open
```

---

## Common Questions

### Q: Why FastAPI instead of Flask?

**A**: FastAPI has several advantages for RAG systems:

| Feature | FastAPI | Flask |
|---------|---------|-------|
| **Speed** | 3-5x faster (async support) | Slower (synchronous) |
| **Type hints** | Built-in validation | Manual validation |
| **Auto-docs** | Interactive `/docs` for free | Need third-party extensions |
| **Async** | Native async/await | Requires extra setup |
| **Modern** | Python 3.7+ features | Older design |

**For RAG specifically**: Async is critical because you're waiting on external APIs (OpenAI). FastAPI can handle 1000+ concurrent users efficiently.

### Q: Do I need to learn HTML/CSS/JavaScript?

**A**: **Not necessarily!** You have options:

**Option 1: Use Streamlit** (Python-only):
```python
import streamlit as st

st.title("🐋 RAG Assistant")
question = st.text_input("Ask a question:")

if st.button("Ask"):
    answer = call_api(question)
    st.write(answer)
```

**Option 2: Use the HTML/CSS/JS provided** (copy-paste, customize later)

**Option 3: Skip the web UI** (just build the API, use `/docs` for testing)

### Q: How much does it cost to run this 24/7?

**A**: Depends on deployment:

| Option | Cost | Pros | Cons |
|--------|------|------|------|
| **Local (your laptop)** | $0 | Free | Not always-on, not accessible remotely |
| **Heroku Free Tier** | $0 (limited) | Easy deploy | Sleeps after 30min inactivity |
| **Heroku Hobby** | $7/month | Always-on | Limited resources |
| **AWS/GCP/Azure** | $10-50/month | Scalable | More complex setup |
| **Railway.app** | $5/month | Simple deploy | Smaller community |

**Plus OpenAI costs**: $0.00002 per 1K tokens (embedding) + $0.00015 per 1K tokens (GPT-4o-mini input)

**Example**: 1000 questions/day = ~$1-2/day OpenAI costs

### Q: Can multiple people use this at the same time?

**A**: Yes! FastAPI is async and can handle concurrent requests.

**However**, you need enough resources:
- **Memory**: FAISS index + chunks loaded in RAM (watch usage)
- **CPU**: Embedding/inference can be CPU-intensive
- **Rate limits**: OpenAI has rate limits (3,500 requests/min for Tier 1)

**For production**: Use a proper server (not your laptop) and consider:
- Load balancing (multiple API instances)
- Caching (don't re-embed same questions)
- Queue systems (for high volume)

### Q: What's the hardest part of Phase 5?

**A**: **CORS and circular imports** are usually the biggest pain points:

**CORS errors** look like:
```
Access to fetch at 'http://localhost:8000/ask' from origin 'http://localhost:3000'
has been blocked by CORS policy
```

**Fixes**:
1. Make sure CORS middleware includes your frontend's origin
2. For development, use `allow_origins=["*"]` (change for production!)
3. Add OPTIONS request handling in middleware (CORS preflight)
4. Try using `127.0.0.1` instead of `localhost` in frontend

**Circular import errors** look like:
```
ImportError: cannot import name 'index' from partially initialized module 'apps.api.main'
```

**Fix**: Use a separate `state.py` module to hold shared state instead of importing between `main.py` and `routes.py`.

**Deployment issues**:
- Environment variables not set (`OPENAI_API_KEY`)
- Port conflicts
- File paths (use absolute paths, not relative)
- Dependencies missing

**Pro tip**: Test locally first, then deploy incrementally.

### Q: How do I add multi-tenancy?

**A**: Follow these steps:

**1. Tag chunks during ingest** (Phase 3 pipeline):
```python
chunk["tenant_id"] = "marine_bio_lab"
```

**2. Store tenant_id in API keys**:
```json
{
  "sk_abc123": {
    "tenant_id": "marine_bio_lab"
  }
}
```

**3. Filter during retrieval**:
```python
def retrieve(question, tenant_id, k=5):
    # ... retrieve chunks ...
    # Filter to only this tenant
    filtered = [c for c in chunks if c["tenant_id"] == tenant_id]
    return filtered[:k]
```

**4. Use tenant_id from API key** (middleware attaches it to request):
```python
@app.post("/ask")
def ask_question(request: AskRequest, api_key_info = Depends(get_api_key_info)):
    tenant_id = api_key_info["tenant_id"]
    chunks = retrieve(question, tenant_id=tenant_id)
```

### Q: Should I build the web UI or just use the API?

**A**: Depends on your goal:

**Just API** if:
- Building a backend for a mobile app
- Integrating with existing systems (Slack bot, Zapier, etc.)
- Prototyping quickly
- You're not comfortable with frontend

**API + Web UI** if:
- Demonstrating to non-technical users
- Building a standalone product
- Showcasing in a portfolio
- Want a polished demo

**Pro tip**: Build API first, add UI later. APIs are more important for production systems.

---

## Next Steps After Phase 5

Once your API and web UI are running:

**Phase 6**: Advanced features
- User accounts and authentication (OAuth, JWT)
- Usage dashboards (visualize metrics over time)
- A/B testing (compare different prompts/models)
- Caching (Redis for faster responses)

**Phase 7**: Production hardening
- Rate limiting (prevent abuse)
- Database for API keys (instead of JSON file)
- Logging (structured logs to file/cloud)
- Monitoring (alerts when system is down)

**Phase 8**: Scaling
- Load balancer (distribute traffic across multiple servers)
- Database for chunks (Postgres + pgvector instead of FAISS)
- CDN for web UI (faster global access)
- Kubernetes (container orchestration)

---

## Estimated Implementation Time

| Component | Time | Difficulty |
|-----------|------|------------|
| Project setup + dependencies | 30 min | Easy |
| FastAPI app core (main.py) | 1 hour | Medium |
| API routes (routes.py) | 1.5 hours | Medium |
| Authentication (auth.py) | 1 hour | Easy |
| Middleware (middleware.py) | 30 min | Easy |
| Web UI HTML/CSS | 1 hour | Easy |
| Web UI JavaScript | 1.5 hours | Medium |
| Integration testing | 1 hour | Easy |
| Deployment (optional) | 2 hours | Hard |
| **Total (API only)** | **4-5 hours** | - |
| **Total (API + Web UI)** | **6-7 hours** | - |
| **Total (+ Deployment)** | **8-10 hours** | - |

---

## Review Checklist

Before implementing:
- [ ] Understand why an API is needed (vs just terminal scripts)
- [ ] Familiar with HTTP request/response cycle
- [ ] Know what FastAPI does (web framework)
- [ ] Understand API key authentication concept
- [ ] Decided: API only, or API + Web UI?
- [ ] Decided: Deploy to cloud, or run locally?
- [ ] Know how to test with `curl` or `/docs`
- [ ] Ready to integrate Phase 4 metrics tracking
- [ ] Considered multi-tenancy (needed now or later?)

---

**Ready to build? This phase transforms your RAG system from a prototype into a production-ready application. Let's make it happen!**
