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


