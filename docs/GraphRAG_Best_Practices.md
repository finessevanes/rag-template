# GraphRAG Best Practices & Learnings

**Date:** October 2025
**Project:** Orca Knowledge Base GraphRAG Implementation

---

## Table of Contents
1. [Overview](#overview)
2. [Key Learnings](#key-learnings)
3. [Entity Extraction Design Decisions](#entity-extraction-design-decisions)
4. [Query Design Patterns](#query-design-patterns)
5. [Common Pitfalls & Solutions](#common-pitfalls--solutions)
6. [Performance Considerations](#performance-considerations)
7. [Best Practices Checklist](#best-practices-checklist)

---

## Overview

GraphRAG combines knowledge graphs (Neo4j) with retrieval-augmented generation (RAG) to answer questions based on structured relationships between entities. Unlike vector-based RAG that finds similar text chunks, GraphRAG traverses entity relationships to find contextually relevant information.

**When to use GraphRAG:**
- Questions about relationships (e.g., "What prey does J-Pod hunt?")
- Multi-hop reasoning (e.g., "What locations do orcas migrate to and what do they eat there?")
- Structured domain knowledge (pods, species, locations, behaviors)

**When vector RAG is better:**
- Open-ended questions requiring full context
- Questions about processes or explanations
- When relationships aren't well-defined

---

## Key Learnings

### 1. Entity Extraction Strictness Controls Graph Density

**The Problem:**
- Too strict: Sparse graph with few relationships → retrieval fails
- Too loose: Hallucinated relationships → incorrect answers

**The Solution:**
We experimented with three levels of strictness in `build_graph.py`:

```python
# STRICT (Initial - didn't work well)
"Only create relations that are explicitly or clearly implied in the text"
# Result: 306 entities, very few relationships

# MODERATE (Final choice - works well)
"Create relations when entities clearly interact or have a connection"
"Infer reasonable relationships (e.g., anatomical features → hunting)"
# Result: Better relationship coverage without hallucination

# LOOSE (Experimental - not recommended)
"Create relations based on domain knowledge about orcas"
# Risk: LLM adds facts not in source documents
```

**Best Practice:** Start moderate, then tune based on precision/recall needs.

---

### 2. Entity Matching is Harder Than It Seems

**The Problem:**
User asks: "What anatomical features help orcas hunt?"
- LLM extracts: `["orcas", "killer whales", "anatomical features"]` (generic terms)
- Graph contains: `["Teeth", "Dorsal Fin", "Flippers"]` (specific entities)
- Result: No matches found ❌

**Solution 1: Fuzzy Matching (didn't fully solve it)**
```cypher
WHERE toLower(e.name) CONTAINS toLower(entity)
```
Still failed because "anatomical features" doesn't match "Teeth"

**Solution 2: Type-Based Retrieval (worked!)**
```python
# Extract both entity names AND types
extraction = {
  "entities": ["Orcas"],
  "types": ["Anatomy"]  # ← Key insight
}

# Query by type
WHERE e.type IN $types
```

**Best Practice:** Always extract **entity types** in addition to entity names. This allows category-based retrieval when specific entity names aren't mentioned.

---

### 3. OPTIONAL vs MATCH in Cypher Queries

**The Problem:**
```cypher
MATCH (e:Entity)
WHERE e.type = "Anatomy"
MATCH p=(e)-[r*1..2]-(n:Entity)  # ← Requires relationships
```

If Anatomy entities have no relationships to other entities, `MATCH` returns ZERO results (even though we found 16 anatomy entities!).

**Why This Happens:**
- `MATCH` is strict: "Find this OR return nothing"
- Our graph had entities but relationships were sparse
- Query failed silently

**The Solution:**
```cypher
MATCH (e:Entity)
WHERE e.type = "Anatomy"
OPTIONAL MATCH p=(e)-[r*1..2]-(n:Entity)  # ← Still returns entities even without relationships
```

**Analogy:**
- `MATCH` = "Find students WHO HAVE A PET" (excludes students without pets)
- `OPTIONAL MATCH` = "Find students, and also show their pet if they have one" (includes all students)

**Best Practice:** Use `OPTIONAL MATCH` for relationship traversal unless relationships are guaranteed to exist.

---

## Entity Extraction Design Decisions

### Entity Types (Domain-Specific)

For the orca knowledge base, we defined:

```python
ENTITY_TYPES = [
    "Orca",        # General orca references
    "Pod",         # Named groups (J-Pod, Southern Residents)
    "Location",    # Geographic locations
    "Prey",        # Species they hunt
    "Researcher",  # Scientists studying orcas
    "Behavior",    # Actions/behaviors (echolocation, breaching)
    "Anatomy",     # Body parts/features
    "Phenomenon"   # Concepts (climate change, pollution)
]
```

**Best Practice:** Define 5-10 entity types specific to your domain. Too few = loss of structure. Too many = confusion.

### Relation Types (Action-Oriented)

```python
RELATION_TYPES = [
    "BELONGS_TO",         # Pod membership
    "HUNTS",             # Predator-prey
    "LIVES_IN",          # Location relationships
    "OBSERVED_BY",       # Research relationships
    "MIGRATES_TO",       # Movement patterns
    "COMMUNICATES_WITH", # Social interactions
    "HAS_TRAIT",         # Anatomical features
    "EXHIBITS",          # Behaviors
    "INTERACTS_WITH"     # General interactions
]
```

**Best Practice:** Use verb-based relationship names in ALL_CAPS. Keep to 10-15 core relationship types.

---

## Query Design Patterns

### Pattern 1: Entity Name + Type Extraction

```python
def extract_entities_from_question(question):
    # Extract BOTH names AND types
    return {
        "entities": ["J-Pod", "Orcas"],     # Specific names
        "types": ["Prey", "Location"]       # Categories
    }
```

**Why:** Handles both specific ("What does J-Pod eat?") and general ("What do orcas eat?") questions.

### Pattern 2: Flexible Cypher Matching

```cypher
MATCH (e:Entity)
WHERE ANY(entity IN $entities
    WHERE e.name = entity                           -- Exact match
       OR toLower(e.name) CONTAINS toLower(entity)  -- Partial match
       OR toLower(entity) CONTAINS toLower(e.name)) -- Reverse partial
   OR e.type IN $types                              -- Type match
WITH DISTINCT e
LIMIT 20
```

**Why:** Maximizes recall without sacrificing too much precision.

### Pattern 3: 1-2 Hop Neighborhood Retrieval

```cypher
OPTIONAL MATCH p=(e)-[r*1..2]-(n:Entity)
```

**Why:**
- 1 hop: Direct relationships (Orca → Salmon)
- 2 hops: Indirect relationships (Orca → J-Pod → Pacific Northwest)
- More hops = slower queries, noisier results

**Best Practice:** Start with 1-2 hops. Only increase if answers are incomplete.

---

## Common Pitfalls & Solutions

### Pitfall 1: Empty Graph Retrieval

**Symptom:** Query extracts entities correctly but returns "No matching entities found"

**Debug Steps:**
1. Run in Neo4j Browser: `MATCH (e:Entity) RETURN e.name, e.type LIMIT 50`
2. Check if entities actually exist
3. If yes, problem is in matching logic
4. If no, problem is in entity extraction during graph build

**Solution:** Add debug logging to see extracted entities vs. graph entities

```python
print(f"Extracted entities: {entities}")
print(f"Extracted types: {types}")
```

### Pitfall 2: Overly Generic Entities

**Symptom:** Graph has entities like "Orcas", "Killer Whales", "Marine Mammals" but no specific features

**Cause:** LLM prompt was too conservative

**Solution:** Update prompt to encourage specific entity extraction:
```python
"Extract SPECIFIC entities like 'Dorsal Fin', 'Teeth', 'Echolocation'"
"Not just general terms like 'anatomy' or 'features'"
```

### Pitfall 3: Relationship Validation Too Strict

**Symptom:** Entities extracted but relationships dropped

**Cause:** In `build_graph.py`:
```python
# This validation is TOO strict
entity_names = {e["name"] for e in entities}
if relation["src"] in entity_names and relation["dst"] in entity_names:
    # Only creates relationship if BOTH entities in same chunk
```

**Solution:** Remove validation or make it cross-chunk aware

---

## Performance Considerations

### Graph Build Performance

**Initial run:**
- 32 chunks → ~5-10 minutes (OpenAI API calls are the bottleneck)
- Cost: ~$0.10-0.50 for gpt-4o-mini

**Optimization options:**
1. Batch chunks before sending to LLM (process 3-5 at once)
2. Use cheaper model (gpt-3.5-turbo) for extraction
3. Cache extraction results to avoid re-runs

### Query Performance

**Indexes are critical:**
```python
CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name)
CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type)
```

**Query time:**
- With indexes: 10-50ms
- Without indexes: 500ms-2s

**Best Practice:** Always create indexes on `name` and `type` properties.

---

## Best Practices Checklist

### During Graph Building
- [ ] Define 5-10 domain-specific entity types
- [ ] Define 10-15 relationship types (verb-based, ALL_CAPS)
- [ ] Set relationship extraction to "moderate" strictness
- [ ] Create Neo4j indexes on `Entity.name` and `Entity.type`
- [ ] Log extraction stats (entities/relations per chunk)
- [ ] Validate with sample queries after building

### During Query/Retrieval
- [ ] Extract both entity names AND types from questions
- [ ] Use flexible matching (exact + partial + type-based)
- [ ] Use `OPTIONAL MATCH` for relationship traversal
- [ ] Limit results (20 entities, 200 relationships max)
- [ ] Format graph facts clearly for LLM consumption
- [ ] Include "Insufficient evidence" handling

### LLM Prompts
- [ ] Extraction: Be specific about what entities/relations to extract
- [ ] Answering: Strict "use ONLY these facts" instruction
- [ ] Answering: Require evidence mapping (which nodes/edges support each claim)
- [ ] Use JSON mode for structured outputs

### Testing & Validation
- [ ] Test with specific questions ("What does J-Pod hunt?")
- [ ] Test with general questions ("What do orcas eat?")
- [ ] Test with multi-hop questions ("Where do J-Pod orcas migrate and what do they hunt there?")
- [ ] Verify in Neo4j Browser: Check entity counts, relationship counts, sample the graph

---

## Quick Reference: When Things Break

| Symptom | Likely Cause | Fix |
|---------|-------------|-----|
| "No matching entities found" | Entity name mismatch | Add type-based retrieval |
| Very few relationships in graph | Extraction too strict | Update prompt to "moderate" |
| Wrong answers despite data exists | Query not finding right entities | Check fuzzy matching logic |
| Query returns empty but entities exist | `MATCH` instead of `OPTIONAL MATCH` | Change to `OPTIONAL MATCH` |
| Slow queries (>1s) | Missing indexes | Create indexes on name/type |
| Too many irrelevant entities | No LIMIT clause | Add `LIMIT 20` |

---

## Example: Full Pipeline

**Question:** "What anatomical features help orcas hunt?"

**Step 1: Entity Extraction**
```python
{
  "entities": ["Orcas"],
  "types": ["Anatomy"]
}
```

**Step 2: Graph Query**
```cypher
MATCH (e:Entity)
WHERE e.type IN ["Anatomy"]
OPTIONAL MATCH p=(e)-[r*1..2]-(n:Entity)
RETURN nodes, relationships
LIMIT 20
```

**Step 3: Format as Facts**
```
**Entities in knowledge graph:**
- Anatomy: Teeth, Dorsal Fin, Flippers, Torpedo-shaped Body

**Relationships:**
- Teeth HAS_TRAIT Sharp
- Dorsal Fin EXHIBITS Stability
```

**Step 4: Answer with LLM**
```
Use ONLY the provided facts to answer...
```

**Output:**
```
**Answer:**
Orcas have several anatomical features that aid in hunting, including teeth,
dorsal fins, flippers, and a torpedo-shaped body.

**Evidence:**
- Teeth (Anatomy entity)
- Dorsal Fin (Anatomy entity)
- Torpedo-shaped Body (Anatomy entity)
```

---

## Future Improvements

1. **Hybrid Retrieval:** Combine graph + vector search
2. **Confidence Scores:** Weight relationships by extraction confidence
3. **Temporal Awareness:** Track when entities/relationships were last updated
4. **Cross-Chunk Relationships:** Link entities mentioned across different chunks
5. **User Feedback Loop:** Allow users to correct wrong extractions

---

## Resources

- Neo4j Cypher Docs: https://neo4j.com/docs/cypher-manual/
- GraphRAG Paper: https://arxiv.org/abs/2404.16130
- This Implementation: `/scripts/graph/build_graph.py`, `/scripts/graph/ask_graph.py`

---

**Last Updated:** October 2025
**Contributors:** Built during gauntlet-prep Phase 2 GraphRAG implementation
