#!/usr/bin/env python3
"""Quick test to verify Neo4j connection"""

import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()

neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
neo4j_user = os.getenv("NEO4J_USER", "neo4j")
neo4j_password = os.getenv("NEO4J_PASSWORD")

print(f"Testing connection to {neo4j_uri}...")

try:
    driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
    driver.verify_connectivity()
    print("✓ Connected to Neo4j successfully!")
    driver.close()
except Exception as e:
    print(f"❌ Connection failed: {e}")
    print("\nMake sure Neo4j is running on the configured URI")
