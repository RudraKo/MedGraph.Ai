
"""
Drug Name Recognition and Fuzzy Matching
"""
import pickle
from pathlib import Path

def recognize_drug_name(query: str, top_n: int = 5, min_score: int = 60):
    """
    Recognize and match drug name from user input or OCR text
    
    Args:
        query: Drug name query (possibly misspelled or OCR'd)
        top_n: Number of top matches to return
        min_score: Minimum confidence score (0-100)
    
    Returns:
        List of (drug_name, confidence_score) tuples
    """
    model_dir = Path(__file__).parent
    
    # Load matcher
    with open(model_dir / "drug_name_matcher.pkl", "rb") as f:
        matcher = pickle.load(f)
    
    # Perform matching
    matches = matcher.match(query, top_n=top_n, min_score=min_score)
    
    return matches

# Example usage
if __name__ == "__main__":
    test_queries = ["asprin", "warfrin", "ibuprofn", "paracetmol", "metformin"]
    
    print("=== Drug Name Recognition Demo ===\n")
    for query in test_queries:
        matches = recognize_drug_name(query, top_n=3)
        print(f"Query: '{query}'")
        if matches:
            for name, score in matches:
                print(f"  → {name} (confidence: {score:.1f}%)")
        else:
            print(f"  → No matches found")
        print()
