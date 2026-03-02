#!/usr/bin/env python3
"""
Drug Name Recognition - Prediction Interface (MongoDB Edition)
"""

import pickle
from pathlib import Path
from rapidfuzz import process, fuzz

def recognize_drug(query: str, top_n: int = 5, threshold: float = 70.0):
    """Recognize drug name with fuzzy matching"""
    model_dir = Path(__file__).parent
    
    with open(model_dir / 'drug_name_matcher_mongodb.pkl', 'rb') as f:
        matcher = pickle.load(f)
    
    drug_names_list = matcher['drug_names']
    
    if not query or not isinstance(query, str):
        return []
    
    query_clean = query.strip().lower()
    
    # Use RapidFuzz for fast fuzzy matching
    matches = process.extract(
        query_clean,
        [name.lower() for name in drug_names_list],
        scorer=fuzz.WRatio,
        limit=top_n
    )
    
    # Filter by threshold and map back to original names
    results = []
    for match_text, score, _ in matches:
        if score >= threshold:
            # Find original name (case-preserved)
            for original_name in drug_names_list:
                if original_name.lower() == match_text:
                    results.append((original_name, score))
                    break
    
    return results

if __name__ == "__main__":
    print("=== Drug Name Recognition Demo (MongoDB Data) ===\n")
    
    test_queries = ['asprin', 'warfarin', 'metformin hcl', 'advil', 'panadol']
    
    for query in test_queries:
        print(f"Query: '{query}'")
        matches = recognize_drug(query, top_n=3)
        
        if matches:
            for idx, (drug_name, score) in enumerate(matches, 1):
                print(f"  {idx}. {drug_name} (confidence: {score:.1f}%)")
        else:
            print("  No matches found")
        print()
