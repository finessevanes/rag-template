# Helper script to create initial dataset
# Save as scripts/eval/create_dataset.py

import json

questions = [
    {
        "question": "What do orcas primarily eat in the Pacific Northwest?",
        "ground_truth": "Orcas in the Pacific Northwest, particularly resident pods, primarily eat Chinook salmon (Oncorhynchus tshawytscha). This salmon species is their preferred prey and critical to their survival.",
        "expected_sources": ["data/raw/orcas.md", "data/raw/diet.txt"],
        "difficulty": "easy",
        "category": "diet"
    },
    {
        "question": "How do orcas use echolocation?",
        "ground_truth": "Orcas use echolocation by emitting high-frequency clicks that bounce off objects in the water. They can interpret the returning echoes to determine the location, size, shape, and even internal structure of prey, allowing them to hunt effectively in murky water or darkness.",
        "expected_sources": ["data/raw/hunting.md"],
        "difficulty": "medium",
        "category": "behavior"
    },
    {
        "question": "What is the social structure of orca pods?",
        "ground_truth": "Orca pods are matriarchal societies led by the oldest female. Offspring stay with their mothers for life, forming tight-knit family groups. Resident pods may contain multiple generations, with complex social bonds and learned behaviors passed down through families.",
        "expected_sources": ["data/raw/social_structure.md", "data/raw/pods.txt"],
        "difficulty": "medium",
        "category": "social"
    },
    {
        "question": "Why are Chinook salmon populations critical to J-Pod?",
        "ground_truth": "J-Pod relies almost exclusively on Chinook salmon as their primary food source. Declines in Chinook populations have been directly linked to increased mortality and reduced reproduction rates in J-Pod. Conservation efforts recognize that protecting J-Pod requires protecting their prey base.",
        "expected_sources": ["data/raw/conservation.md", "data/raw/j-pod.txt"],
        "difficulty": "hard",
        "category": "conservation"
    },
    {
        "question": "What is the capital of France?",  # Negative test case
        "ground_truth": "This question cannot be answered from the provided documents about orcas.",
        "expected_sources": [],
        "difficulty": "easy",
        "category": "out_of_scope"
    }
]

# Write to file
with open("eval/questions.jsonl", 'w', encoding='utf-8') as f:
    for q in questions:
        f.write(json.dumps(q) + "\n")

print(f"Created eval/questions.jsonl with {len(questions)} questions")