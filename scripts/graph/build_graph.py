#!/usr/bin/env python3
"""
Build knowledge graph from chunks.jsonl
- Reads data/processed/chunks.jsonl
- Extracts entities and relations via OpenAI
- Upserts to Neo4j via Cypher
"""

import json
import os
import sys
from pathlib import Path
from typing import List, Dict
from dotenv import load_dotenv
from neo4j import GraphDatabase
from openai import OpenAI

# Load environment variables
load_dotenv()

# Entity/Relation types based on orca domain
ENTITY_TYPES = ["Orca", "Pod", "Location", "Prey", "Researcher", "Behavior", "Anatomy", "Phenomenon"]
RELATION_TYPES = ["BELONGS_TO", "HUNTS", "LIVES_IN", "OBSERVED_BY", "MIGRATES_TO",
                  "COMMUNICATES_WITH", "HAS_TRAIT", "EXHIBITS", "INTERACTS_WITH"]


class GraphBuilder:
    def __init__(self):
        # Initialize OpenAI client
        self.openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

        # Initialize Neo4j driver
        neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        neo4j_user = os.getenv("NEO4J_USER", "neo4j")
        neo4j_password = os.getenv("NEO4J_PASSWORD")

        if not neo4j_password:
            raise ValueError("NEO4J_PASSWORD not set in environment")

        self.driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))

        # Stats
        self.stats = {
            "chunks_processed": 0,
            "entities_extracted": 0,
            "relations_extracted": 0,
            "errors": 0
        }

    def close(self):
        """Close Neo4j connection"""
        self.driver.close()

    def extract_entities_and_relations(self, text: str, chunk_id: str) -> Dict:
        """
        Use OpenAI to extract entities and relations from text
        Returns: {"entities": [...], "relations": [...]}
        """
        prompt = f"""You are an expert at extracting structured knowledge from text about orcas (killer whales).

Extract entities and relationships from the following text. Focus on:

**Entity Types**: {', '.join(ENTITY_TYPES)}
**Relation Types**: {', '.join(RELATION_TYPES)}

Rules:
1. Extract specific, named entities (e.g., "J-Pod", "Chinook Salmon", "Pacific Northwest")
2. Also extract important general concepts (e.g., "Echolocation", "Matriarchal Structure")
3. Keep entity names concise but descriptive
4. Create relations when entities clearly interact or have a connection
5. Infer reasonable relationships (e.g., anatomical features that help with hunting, behaviors used for communication)
6. Use the provided relation types when possible

Return a JSON object with this structure:
{{
  "entities": [
    {{"name": "Entity Name", "type": "EntityType"}},
    ...
  ],
  "relations": [
    {{"src": "Source Entity", "type": "RELATION_TYPE", "dst": "Destination Entity"}},
    ...
  ]
}}

Text to analyze:
{text[:2000]}

Return ONLY valid JSON, no other text."""

        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                response_format={"type": "json_object"}
            )

            result = json.loads(response.choices[0].message.content)

            # Validate structure
            if "entities" not in result:
                result["entities"] = []
            if "relations" not in result:
                result["relations"] = []

            return result

        except Exception as e:
            print(f"  ⚠️  Error extracting from chunk {chunk_id}: {e}")
            self.stats["errors"] += 1
            return {"entities": [], "relations": []}

    def upsert_entity(self, tx, entity: Dict, chunk_id: str):
        """Upsert a single entity node"""
        query = """
        MERGE (e:Entity {name: $name})
        SET e.type = $type,
            e.last_seen = timestamp()
        WITH e
        MERGE (e)-[:MENTIONED_IN]->(c:Chunk {id: $chunk_id})
        """
        tx.run(query, name=entity["name"], type=entity["type"], chunk_id=chunk_id)

    def upsert_relation(self, tx, relation: Dict):
        """Upsert a relationship between entities"""
        # Use dynamic relationship type
        query = f"""
        MERGE (src:Entity {{name: $src}})
        MERGE (dst:Entity {{name: $dst}})
        MERGE (src)-[r:{relation["type"]}]->(dst)
        SET r.last_seen = timestamp()
        """
        tx.run(query, src=relation["src"], dst=relation["dst"])

    def upsert_to_neo4j(self, entities: List[Dict], relations: List[Dict], chunk_id: str):
        """Upsert entities and relations to Neo4j"""
        with self.driver.session() as session:
            # Upsert entities
            for entity in entities:
                session.execute_write(self.upsert_entity, entity, chunk_id)
                self.stats["entities_extracted"] += 1

            # Upsert relations
            for relation in relations:
                # Verify src/dst entities exist in our extracted entities
                entity_names = {e["name"] for e in entities}
                if relation["src"] in entity_names and relation["dst"] in entity_names:
                    session.execute_write(self.upsert_relation, relation)
                    self.stats["relations_extracted"] += 1

    def create_indexes(self):
        """Create indexes for performance"""
        with self.driver.session() as session:
            session.run("CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name)")
            session.run("CREATE INDEX chunk_id IF NOT EXISTS FOR (c:Chunk) ON (c.id)")
        print("✓ Created Neo4j indexes")

    def process_chunks(self, chunks_file: Path):
        """Main processing loop"""
        print(f"Reading chunks from: {chunks_file}")

        with open(chunks_file, "r") as f:
            for line in f:
                chunk = json.loads(line)
                chunk_id = chunk["id"]
                text = chunk["text"]

                self.stats["chunks_processed"] += 1

                # Progress indicator
                if self.stats["chunks_processed"] % 5 == 0:
                    print(f"  Processed {self.stats['chunks_processed']} chunks...")

                # Extract entities and relations
                result = self.extract_entities_and_relations(text, chunk_id)

                # Upsert to Neo4j
                if result["entities"] or result["relations"]:
                    self.upsert_to_neo4j(
                        result["entities"],
                        result["relations"],
                        chunk_id
                    )

        print("\n" + "="*50)
        print("Graph Build Complete!")
        print("="*50)
        print(f"Chunks processed:     {self.stats['chunks_processed']}")
        print(f"Entities extracted:   {self.stats['entities_extracted']}")
        print(f"Relations extracted:  {self.stats['relations_extracted']}")
        print(f"Errors:               {self.stats['errors']}")
        print("="*50)


def main():
    # Define paths
    repo_root = Path(__file__).parent.parent.parent
    chunks_file = repo_root / "data" / "processed" / "chunks.jsonl"

    if not chunks_file.exists():
        print(f"❌ Error: {chunks_file} not found")
        print("Run your chunking pipeline first!")
        sys.exit(1)

    # Build the graph
    builder = GraphBuilder()

    try:
        # Create indexes first
        builder.create_indexes()

        # Process all chunks
        builder.process_chunks(chunks_file)

    except Exception as e:
        print(f"❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    finally:
        builder.close()
        print("\n✓ Neo4j connection closed")


if __name__ == "__main__":
    main()
