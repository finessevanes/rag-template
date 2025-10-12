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