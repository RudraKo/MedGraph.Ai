"""
MedGraph.AI - Drug Name Entity Recognition & Fuzzy Matching Model
Train models to improve drug name recognition from OCR and user input.
"""

import os
import sys
import pandas as pd
import numpy as np
import pickle
from datetime import datetime
from pathlib import Path
from collections import Counter

# ML Libraries
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from fuzzywuzzy import fuzz, process
import re

# Configuration
DATA_DIR = Path(__file__).parent.parent / "Data"
MODEL_DIR = Path(__file__).parent / "trained_models"
MODEL_DIR.mkdir(exist_ok=True)

print("=" * 70)
print("🔍 MedGraph.AI - Drug Name Recognition Model Training")
print("=" * 70)
print(f"📅 Training Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print()

# ============================================================================
# STEP 1: Load Drug Names from Multiple Sources
# ============================================================================
print("📊 STEP 1: Loading Drug Name Databases...")
print("-" * 70)

drug_names = set()

# Source 1: DDI Data
try:
    df_ddi = pd.read_csv(DATA_DIR / "DDI_data.csv")
    drug_names.update(df_ddi['drug1_name'].dropna().unique())
    drug_names.update(df_ddi['drug2_name'].dropna().unique())
    print(f"✅ Loaded {len(df_ddi):,} interactions from DDI_data.csv")
except Exception as e:
    print(f"⚠️  Could not load DDI_data.csv: {e}")

# Source 2: Medicine Dataset
try:
    df_meds = pd.read_csv(DATA_DIR / "medicine_dataset.csv", low_memory=False)
    if 'name' in df_meds.columns:
        drug_names.update(df_meds['name'].dropna().unique())
    print(f"✅ Loaded {len(df_meds):,} medicines from medicine_dataset.csv")
except Exception as e:
    print(f"⚠️  Could not load medicine_dataset.csv: {e}")

# Source 3: Cleaned Medicines
try:
    df_cleaned = pd.read_csv(DATA_DIR / "cleaned_medicines.csv")
    if 'med_name' in df_cleaned.columns:
        drug_names.update(df_cleaned['med_name'].dropna().unique())
    if 'generic_name' in df_cleaned.columns:
        drug_names.update(df_cleaned['generic_name'].dropna().unique())
    print(f"✅ Loaded {len(df_cleaned):,} medicines from cleaned_medicines.csv")
except Exception as e:
    print(f"⚠️  Could not load cleaned_medicines.csv: {e}")

# Source 4: DrugBank Vocabulary
try:
    df_vocab = pd.read_csv(DATA_DIR / "drugbank vocabulary.csv")
    # Dynamically find name columns
    for col in df_vocab.columns:
        if 'name' in col.lower():
            drug_names.update(df_vocab[col].dropna().unique())
    print(f"✅ Loaded {len(df_vocab):,} entries from drugbank vocabulary.csv")
except Exception as e:
    print(f"⚠️  Could not load drugbank vocabulary.csv: {e}")

# Clean and normalize drug names
drug_names = {name.strip() for name in drug_names if pd.notna(name) and len(str(name).strip()) > 2}
drug_names_list = sorted(list(drug_names))

print(f"\n📊 Total Unique Drug Names: {len(drug_names_list):,}")

# ============================================================================
# STEP 2: Create Normalized Drug Name Dictionary
# ============================================================================
print("\n🔧 STEP 2: Creating Normalized Drug Name Dictionary...")
print("-" * 70)

def normalize_drug_name(name):
    """Normalize drug name for matching"""
    name = str(name).lower().strip()
    # Remove common suffixes/prefixes
    name = re.sub(r'\\b(tablet|capsule|injection|syrup|mg|ml|%|suspension)s?\\b', '', name)
    # Remove special characters except spaces and hyphens
    name = re.sub(r'[^a-z0-9\\s-]', '', name)
    # Normalize whitespace
    name = ' '.join(name.split())
    return name

# Create mapping of normalized to original names
normalized_mapping = {}
for name in drug_names_list:
    normalized = normalize_drug_name(name)
    if normalized not in normalized_mapping:
        normalized_mapping[normalized] = []
    normalized_mapping[normalized].append(name)

print(f"✅ Created normalized mapping for {len(normalized_mapping):,} unique patterns")

# Save the drug name list
drug_names_df = pd.DataFrame({
    'original_name': drug_names_list,
    'normalized_name': [normalize_drug_name(n) for n in drug_names_list]
})
drug_names_df.to_csv(MODEL_DIR / 'drug_names_database.csv', index=False)
print(f"💾 Saved drug names database: drug_names_database.csv")

# ============================================================================
# STEP 3: Build TF-IDF Vectorizer for Drug Names
# ============================================================================
print("\n📝 STEP 3: Building TF-IDF Vectorizer for Drug Names...")
print("-" * 70)

# Character-level n-grams for better fuzzy matching
char_vectorizer = TfidfVectorizer(
    analyzer='char',
    ngram_range=(2, 4),
    max_features=5000,
    lowercase=True
)

# Word-level n-grams
word_vectorizer = TfidfVectorizer(
    analyzer='word',
    ngram_range=(1, 2),
    max_features=3000,
    lowercase=True
)

# Fit vectorizers on normalized names
char_matrix = char_vectorizer.fit_transform([normalize_drug_name(n) for n in drug_names_list])
word_matrix = word_vectorizer.fit_transform([normalize_drug_name(n) for n in drug_names_list])

print(f"✅ Character-level TF-IDF: {char_matrix.shape}")
print(f"✅ Word-level TF-IDF: {word_matrix.shape}")

# Save vectorizers
with open(MODEL_DIR / 'drug_char_vectorizer.pkl', 'wb') as f:
    pickle.dump(char_vectorizer, f)
with open(MODEL_DIR / 'drug_word_vectorizer.pkl', 'wb') as f:
    pickle.dump(word_vectorizer, f)

print(f"💾 Saved TF-IDF vectorizers")

# ============================================================================
# STEP 4: Create Advanced Fuzzy Matcher
# ============================================================================
print("\n🎯 STEP 4: Creating Advanced Fuzzy Matching System...")
print("-" * 70)

class DrugNameMatcher:
    """Advanced drug name matcher using multiple strategies"""
    
    def __init__(self, drug_names_list, char_vectorizer, word_vectorizer, normalized_mapping):
        self.drug_names = drug_names_list
        self.char_vectorizer = char_vectorizer
        self.word_vectorizer = word_vectorizer
        self.normalized_mapping = normalized_mapping
        self.char_matrix = char_vectorizer.transform([normalize_drug_name(n) for n in drug_names_list])
        self.word_matrix = word_vectorizer.transform([normalize_drug_name(n) for n in drug_names_list])
    
    def match(self, query, top_n=5, min_score=60):
        """
        Match a query string to drug names using multiple strategies
        Returns list of (name, score) tuples
        """
        query_normalized = normalize_drug_name(query)
        
        # Strategy 1: Exact match
        if query_normalized in [normalize_drug_name(n) for n in self.drug_names]:
            exact_matches = [n for n in self.drug_names if normalize_drug_name(n) == query_normalized]
            return [(match, 100) for match in exact_matches[:top_n]]
        
        # Strategy 2: Fuzzy string matching with fuzzywuzzy
        fuzzy_matches = process.extract(
            query, 
            self.drug_names, 
            scorer=fuzz.token_sort_ratio, 
            limit=top_n * 2
        )
        
        # Strategy 3: TF-IDF similarity (character-level)
        from sklearn.metrics.pairwise import cosine_similarity
        query_char = self.char_vectorizer.transform([query_normalized])
        char_sims = cosine_similarity(query_char, self.char_matrix)[0]
        char_top_indices = np.argsort(char_sims)[-top_n * 2:][::-1]
        char_matches = [(self.drug_names[i], char_sims[i] * 100) for i in char_top_indices]
        
        # Combine results
        combined_scores = {}
        for name, score in fuzzy_matches:
            combined_scores[name] = combined_scores.get(name, 0) + score
        for name, score in char_matches:
            combined_scores[name] = combined_scores.get(name, 0) + score
        
        # Sort by combined score
        results = sorted(
            [(name, score / 2) for name, score in combined_scores.items()],  # Average the scores
            key=lambda x: x[1],
            reverse=True
        )
        
        # Filter by minimum score
        results = [(name, score) for name, score in results if score >= min_score]
        
        return results[:top_n]

# Create matcher instance
matcher = DrugNameMatcher(drug_names_list, char_vectorizer, word_vectorizer, normalized_mapping)

# Test the matcher
print("\n🧪 Testing Fuzzy Matcher:")
test_queries = ["asprin", "warfrin", "metformin", "paracetmol", "ibuprofn"]
for query in test_queries:
    matches = matcher.match(query, top_n=3, min_score=50)
    if matches:
        print(f"   '{query}' → {matches[0][0]} (score: {matches[0][1]:.1f})")
    else:
        print(f"   '{query}' → No matches found")

# Save matcher
with open(MODEL_DIR / 'drug_name_matcher.pkl', 'wb') as f:
    pickle.dump(matcher, f)
print(f"\n💾 Saved drug name matcher")

# ============================================================================
# STEP 5: Generate Common Misspellings and Variations
# ============================================================================
print("\n📚 STEP 5: Generating Common Variations...")
print("-" * 70)

# Common drug name variations
common_drugs = [
    'Aspirin', 'Ibuprofen', 'Paracetamol', 'Amoxicillin', 'Metformin', 
    'Lisinopril', 'Atorvastatin', 'Warfarin', 'Omeprazole', 'Levothyroxine'
]

variations_data = []
for drug in common_drugs:
    if drug in drug_names:
        # Generate variations
        variations = [
            drug.lower(),  # lowercase
            drug.upper(),  # uppercase
            drug.replace('i', 'y'),  # i/y swap
            drug[:-1] if len(drug) > 3 else drug,  # missing last char
            drug[1:] if len(drug) > 3 else drug,  # missing first char
        ]
        
        for var in variations:
            matches = matcher.match(var, top_n=1)
            if matches:
                variations_data.append({
                    'query': var,
                    'matched_name': matches[0][0],
                    'score': matches[0][1],
                    'original': drug
                })

if variations_data:
    variations_df = pd.DataFrame(variations_data)
    variations_df.to_csv(MODEL_DIR / 'name_variations_test.csv', index=False)
    print(f"✅ Generated {len(variations_df)} variation test cases")

# ============================================================================
# STEP 6: Create Prediction Interface
# ============================================================================
print("\n🔮 STEP 6: Creating Prediction Interface...")
print("-" * 70)

prediction_code = '''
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
    model_dir = Path(__file__).parent / "trained_models"
    
    # Load matcher
    with open(model_dir / "drug_name_matcher.pkl", "rb") as f:
        matcher = pickle.load(f)
    
    # Perform matching
    matches = matcher.match(query, top_n=top_n, min_score=min_score)
    
    return matches

# Example usage
if __name__ == "__main__":
    test_queries = ["asprin", "warfrin", "ibuprofn", "paracetmol", "metformin"]
    
    print("=== Drug Name Recognition Demo ===\\n")
    for query in test_queries:
        matches = recognize_drug_name(query, top_n=3)
        print(f"Query: '{query}'")
        if matches:
            for name, score in matches:
                print(f"  → {name} (confidence: {score:.1f}%)")
        else:
            print(f"  → No matches found")
        print()
'''

with open(MODEL_DIR / 'recognize_drug.py', 'w') as f:
    f.write(prediction_code)
print(f"✅ Created recognition script: recognize_drug.py")

# ============================================================================
# FINAL SUMMARY
# ============================================================================
print("\n" + "=" * 70)
print("🎉 DRUG NAME RECOGNITION MODEL TRAINING COMPLETE!")
print("=" * 70)
print(f"\n📊 Summary:")
print(f"   Total Drug Names: {len(drug_names_list):,}")
print(f"   Normalized Patterns: {len(normalized_mapping):,}")
print(f"   Character N-grams: {char_matrix.shape[1]:,}")
print(f"   Word N-grams: {word_matrix.shape[1]:,}")
print(f"\n📁 Saved Files:")
print(f"   • {MODEL_DIR}/drug_names_database.csv")
print(f"   • {MODEL_DIR}/drug_char_vectorizer.pkl")
print(f"   • {MODEL_DIR}/drug_word_vectorizer.pkl")
print(f"   • {MODEL_DIR}/drug_name_matcher.pkl")
print(f"   • {MODEL_DIR}/name_variations_test.csv")
print(f"   • {MODEL_DIR}/recognize_drug.py")
print(f"\n🚀 Usage:")
print(f"   python3 backend/trained_models/recognize_drug.py")
print("\n" + "=" * 70)
