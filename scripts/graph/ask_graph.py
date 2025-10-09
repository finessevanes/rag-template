#!/usr/bin/env python3
"""
GraphRAG query system
- Extract entities from question using LLM
- Query Neo4j for relevant subgraph (1-2 hops)
- Summarize graph into facts
- Answer using only graph facts
"""

import json
import os
import sys
from typing import List, Dict
from dotenv import load_dotenv
from neo4j import GraphDatabase
from openai import OpenAI

# Load environment variables
load_dotenv()


class GraphRAG:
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

    def close(self):
        """Close Neo4j connection"""
        self.driver.close()

    def extract_entities_from_question(self, question: str) -> Dict:
        """
        Use LLM to extract entity names and types from the question
        Returns: {"entities": [...], "types": [...]}
        """
        prompt = f"""Extract key entity names AND entity types from this question about orcas (killer whales).

Question: {question}

Entity names: Specific named entities (e.g., "J-Pod", "Chinook Salmon", "Puget Sound", "Teeth")
Entity types: Categories mentioned (e.g., "Anatomy", "Behavior", "Prey", "Location", "Pod")

Return a JSON object with this structure:
{{
  "entities": ["Entity 1", "Entity 2", ...],
  "types": ["Type1", "Type2", ...]
}}

Examples:
- "What do orcas hunt?" → {{"entities": ["Orcas"], "types": ["Prey"]}}
- "What anatomical features help orcas hunt?" → {{"entities": ["Orcas"], "types": ["Anatomy"]}}
- "How does J-Pod communicate?" → {{"entities": ["J-Pod"], "types": ["Behavior"]}}

Return ONLY valid JSON, no other text."""

        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                response_format={"type": "json_object"}
            )

            result = json.loads(response.choices[0].message.content)
            entities = result.get("entities", [])
            types = result.get("types", [])

            print(f"Extracted entities: {', '.join(entities) if entities else 'none'}")
            print(f"Extracted types: {', '.join(types) if types else 'none'}")

            return {"entities": entities, "types": types}

        except Exception as e:
            print(f"Error extracting entities: {e}")
            return {"entities": [], "types": []}

    def retrieve_subgraph(self, entities: List[str], types: List[str] = None) -> Dict:
        """
        Query Neo4j for subgraph around the extracted entities (1-2 hops)
        Also supports filtering by entity types
        Returns: {"nodes": [...], "relationships": [...]}
        """
        if not entities and not types:
            return {"nodes": [], "relationships": []}

        types = types or []

        # Match by entity name OR by entity type
        query = """
        MATCH (e:Entity)
        WHERE ANY(entity IN $entities
            WHERE e.name = entity
               OR toLower(e.name) CONTAINS toLower(entity)
               OR toLower(entity) CONTAINS toLower(e.name))
           OR e.type IN $types
        WITH DISTINCT e
        LIMIT 20

        // Get 1-2 hop neighborhood (OPTIONAL - don't require relationships)
        OPTIONAL MATCH p=(e)-[r*1..2]-(n:Entity)

        // Collect all nodes (matched entities + their neighbors)
        WITH COLLECT(DISTINCT e) + COLLECT(DISTINCT n) AS all_nodes, COLLECT(p) AS all_paths

        // Extract unique nodes
        UNWIND all_nodes AS node
        WITH COLLECT(DISTINCT {name: node.name, type: node.type}) AS nodes, all_paths

        // Extract relationships from paths
        UNWIND all_paths AS path
        UNWIND relationships(path) AS rel
        WITH nodes, COLLECT(DISTINCT {
            src: startNode(rel).name,
            type: type(rel),
            dst: endNode(rel).name
        }) AS rels

        RETURN nodes, rels
        """

        try:
            with self.driver.session() as session:
                result = session.run(query, entities=entities, types=types)
                record = result.single()

                if not record or not record["nodes"]:
                    print("No matching entities found in graph")
                    print(f"Tried to match entities: {entities}")
                    print(f"Tried to match types: {types}")
                    return {"nodes": [], "relationships": []}

                nodes = record["nodes"]
                relationships = record["rels"]

                print(f"Retrieved {len(nodes)} nodes, {len(relationships)} relationships")

                return {
                    "nodes": nodes,
                    "relationships": relationships
                }

        except Exception as e:
            print(f"Error querying Neo4j: {e}")
            return {"nodes": [], "relationships": []}

    def format_graph_as_facts(self, graph_data: Dict) -> str:
        """
        Convert graph nodes and relationships into bullet-point facts
        """
        if not graph_data["nodes"] and not graph_data["relationships"]:
            return "No relevant information found in the knowledge graph."

        facts = []

        # Group entities by type
        entities_by_type = {}
        for node in graph_data["nodes"]:
            node_type = node.get("type", "Unknown")
            if node_type not in entities_by_type:
                entities_by_type[node_type] = []
            entities_by_type[node_type].append(node["name"])

        # Add entity facts
        facts.append("**Entities in knowledge graph:**")
        for entity_type, names in sorted(entities_by_type.items()):
            facts.append(f"- {entity_type}: {', '.join(set(names))}")

        # Add relationship facts
        if graph_data["relationships"]:
            facts.append("\n**Relationships:**")
            for rel in graph_data["relationships"]:
                facts.append(f"- {rel['src']} {rel['type']} {rel['dst']}")

        return "\n".join(facts)

    def answer_with_graph(self, question: str, facts: str) -> str:
        """
        Use LLM to answer the question using ONLY the provided graph facts
        """
        prompt = f"""Use ONLY the provided entities and relationships to answer the question.

Rules:
1. Base your answer ONLY on the facts provided below
2. If the facts don't contain enough information, say "Insufficient evidence in the knowledge graph" and explain what's missing
3. Map each claim to specific node(s) or edge(s) under "Evidence:"
4. Be concise (3-6 sentences)

Question: {question}

Knowledge Graph Facts:
{facts}

Provide your answer in this format:

**Answer:**
[Your answer here]

**Evidence:**
- [Specific nodes/edges that support each claim]
"""

        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2
            )

            return response.choices[0].message.content

        except Exception as e:
            return f"Error generating answer: {e}"

    def ask(self, question: str) -> str:
        """
        Full GraphRAG pipeline
        """
        print(f"\nQuestion: {question}\n")

        # Step 1: Extract entities and types from question
        extraction = self.extract_entities_from_question(question)
        entities = extraction["entities"]
        types = extraction["types"]

        if not entities and not types:
            return "Could not extract any entities or types from the question."

        # Step 2: Retrieve subgraph from Neo4j
        graph_data = self.retrieve_subgraph(entities, types)

        # Step 3: Format graph as facts
        facts = self.format_graph_as_facts(graph_data)
        print(f"\nGraph Facts:\n{facts}\n")

        # Step 4: Answer using only graph facts
        print("Generating answer...\n")
        answer = self.answer_with_graph(question, facts)

        return answer


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/graph/ask_graph.py \"Your question here\"")
        print("\nExample:")
        print('  python scripts/graph/ask_graph.py "What prey species does J-Pod hunt?"')
        sys.exit(1)

    question = " ".join(sys.argv[1:])

    # Initialize GraphRAG
    rag = GraphRAG()

    try:
        # Ask question
        answer = rag.ask(question)

        # Print answer
        print("=" * 60)
        print(answer)
        print("=" * 60)

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    finally:
        rag.close()


if __name__ == "__main__":
    main()
