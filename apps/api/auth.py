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