"""
MedGraph.AI - Drug Name Recognition Training (MongoDB Atlas Version)
Train drug name recognition models by fetching data from MongoDB Atlas.

ARCHITECTURE:
CSV Files → ETL (seed_atlas.py) → MongoDB Atlas → This Script → Drug Recognition Models
"""

import os
import sys
import pandas as pd
import numpy as np
import pickle
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Tuple

# Database
from pymongo import MongoClient
from dotenv import load_dotenv
import certifi

# Text Processing
from sklearn.feature_extraction.text import TfidfVectorizer
from rapidfuzz import process, fuzz

import warnings
warnings.filterwarnings('ignore')

# Configuration
load_dotenv()
MONGO_URI = os.getenv('MONGO_URI')
MODEL_DIR = Path(__file__).parent / "trained_models"
MODEL_DIR.mkdir(exist_ok=True)

print("=" * 70)
print("🔍 MedGraph.AI - Drug Name Recognition Training (MongoDB Atlas)")
print("=" * 70)
print(f"📅 Training Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"💾 Model Directory: {MODEL_DIR}")
print(f"🗄️  Data Source: MongoDB Atlas")
print()

# ============================================================================
# STEP 0: Connect to MongoDB Atlas
# ============================================================================
print("🔌 STEP 0: Connecting to MongoDB Atlas...")
print("-" * 70)

if not MONGO_URI:
    print("❌ ERROR: MONGO_URI not found in .env file")
    sys.exit(1)

try:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=10000, tls=True, tlsCAFile=certifi.where())
    client.admin.command('ping')
    db = client['medgraph_ai']
    print("✅ Connected to MongoDB Atlas")
    
    # Check available collections
    collections = db.list_collection_names()
    print(f"📊 Available Collections: {collections}")
    
    for col in ['drugs', 'compositions']:
        count = db[col].count_documents({})
        print(f"   • {col}: {count:,} documents")
    
except Exception as e:
    print(f"❌ MongoDB connection failed: {e}")
    print("\n💡 Make sure to run seed_atlas.py first to populate the database!")
    sys.exit(1)

# ============================================================================
# STEP 1: Fetch Drug Names from MongoDB
# ============================================================================
print("\n📊 STEP 1: Fetching Drug Names from MongoDB...")
print("-" * 70)

all_drug_names = set()
sources_count = {}

try:
    # Fetch from 'drugs' collection
    print("⏳ Querying 'drugs' collection...")
    # Note: ETL creates 'medicine name', 'brand_name', 'generic_name' (not 'name')
    drugs_cursor = db['drugs'].find({}, {
        'name': 1, 
        'medicine name': 1,  # Field with space from ETL
        'brand_name': 1, 
        'generic_name': 1, 
        '_id': 0
    })
    drugs_list = list(drugs_cursor)
    
    for drug in drugs_list:
        # Check multiple possible name fields (ETL creates different field names)
        for name_field in ['name', 'medicine name', 'brand_name', 'generic_name']:
            if name_field in drug and drug[name_field]:
                all_drug_names.add(str(drug[name_field]).strip())
    
    sources_count['drugs'] = len(drugs_list)
    print(f"✅ Fetched {len(drugs_list):,} drugs from 'drugs' collection")
    
    # Fetch from 'compositions' collection
    print("⏳ Querying 'compositions' collection...")
    # Note: ETL creates 'generic_name' and 'composition_array' (not 'medicine_name' and 'composition')
    compositions_cursor = db['compositions'].find({}, {
        'medicine_name': 1, 
        'generic_name': 1,  # Actual field from ETL
        'composition': 1, 
        'composition_array': 1,  # Actual field from ETL (structured array)
        '_id': 0
    })
    compositions_list = list(compositions_cursor)
    
    for comp in compositions_list:
        # Check both field names (medicine_name for future, generic_name from current ETL)
        if 'medicine_name' in comp and comp['medicine_name']:
            all_drug_names.add(comp['medicine_name'].strip())
        elif 'generic_name' in comp and comp['generic_name']:
            all_drug_names.add(comp['generic_name'].strip())
        
        # Handle composition (string format)
        if 'composition' in comp and comp['composition']:
            for drug in str(comp['composition']).split('+'):
                drug_cleaned = drug.strip()
                if drug_cleaned:
                    all_drug_names.add(drug_cleaned)
        
        # Handle composition_array (structured format from ETL)
        if 'composition_array' in comp and isinstance(comp['composition_array'], list):
            for component_obj in comp['composition_array']:
                if isinstance(component_obj, dict) and 'component' in component_obj:
                    component_name = str(component_obj['component']).strip()
                    if component_name:
                        all_drug_names.add(component_name)
    
    sources_count['compositions'] = len(compositions_list)
    print(f"✅ Fetched {len(compositions_list):,} medicines from 'compositions' collection")
    
    # Fetch drug names from 'interactions' collection
    print("⏳ Querying 'interactions' collection for drug names...")
    interactions_cursor = db['interactions'].find({}, {'drug1_name': 1, 'drug2_name': 1, '_id': 0})
    interactions_list = list(interactions_cursor)
    
    for interaction in interactions_list:
        if 'drug1_name' in interaction and interaction['drug1_name']:
            all_drug_names.add(interaction['drug1_name'].strip())
        if 'drug2_name' in interaction and interaction['drug2_name']:
            all_drug_names.add(interaction['drug2_name'].strip())
    
    sources_count['interactions'] = len(interactions_list)
    print(f"✅ Fetched {len(interactions_list):,} interactions")
    
    # Remove empty strings
    all_drug_names.discard('')
    
    print(f"\n✅ Total Unique Drug Names: {len(all_drug_names):,}")
    
except Exception as e:
    print(f"❌ Error fetching data from MongoDB: {e}")
    sys.exit(1)

# ============================================================================
# STEP 2: Create Normalized Drug Name Dictionary
# ============================================================================
print("\n🔧 STEP 2: Creating Normalized Drug Name Dictionary...")
print("-" * 70)

# Create DataFrame
drug_names_list = sorted(list(all_drug_names))
df_drugs = pd.DataFrame({
    'drug_name': drug_names_list,
    'normalized': [name.lower().strip() for name in drug_names_list]
})

print(f"✅ Created normalized mapping for {len(df_drugs):,} unique drug names")

# Save to CSV
drug_db_path = MODEL_DIR / 'drug_names_database_mongodb.csv'
df_drugs.to_csv(drug_db_path, index=False)
print(f"💾 Saved drug names database: {drug_db_path.name}")

# ============================================================================
# STEP 3: Build TF-IDF Vectorizers
# ============================================================================
print("\n📝 STEP 3: Building TF-IDF Vectorizers for Drug Names...")
print("-" * 70)

# Character-level TF-IDF (for fuzzy matching)
char_vectorizer = TfidfVectorizer(
    analyzer='char',
    ngram_range=(2, 4),
    max_features=5000,
    lowercase=True
)

char_features = char_vectorizer.fit_transform(drug_names_list)
print(f"✅ Character-level TF-IDF: {char_features.shape}")

# Word-level TF-IDF
word_vectorizer = TfidfVectorizer(
    analyzer='word',
    ngram_range=(1, 2),
    max_features=3000,
    lowercase=True
)

word_features = word_vectorizer.fit_transform(drug_names_list)
print(f"✅ Word-level TF-IDF: {word_features.shape}")

# Save vectorizers
with open(MODEL_DIR / 'drug_char_vectorizer_mongodb.pkl', 'wb') as f:
    pickle.dump(char_vectorizer, f)

with open(MODEL_DIR / 'drug_word_vectorizer_mongodb.pkl', 'wb') as f:
    pickle.dump(word_vectorizer, f)

print(f"💾 Saved TF-IDF vectorizers")

# ============================================================================
# STEP 4: Create Advanced Fuzzy Matching System
# ============================================================================
print("\n🎯 STEP 4: Creating Advanced Fuzzy Matching System...")
print("-" * 70)

def fuzzy_match_drug_name(query: str, top_n: int = 5, threshold: float = 70.0) -> List[Tuple[str, float]]:
    """
    Fuzzy match drug name using RapidFuzz
    
    Args:
        query: Drug name to search
        top_n: Number of top matches to return
        threshold: Minimum score threshold (0-100)
    
    Returns:
        List of (drug_name, score) tuples
    """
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

# Create matcher object (without function reference for pickling)
drug_matcher = {
    'drug_names': drug_names_list,
    'char_vectorizer': char_vectorizer,
    'word_vectorizer': word_vectorizer,
    'metadata': {
        'total_drugs': len(drug_names_list),
        'data_source': 'MongoDB Atlas',
        'collections_used': list(sources_count.keys()),
        'training_date': datetime.now().isoformat()
    }
}

# Test fuzzy matching
print("\n🧪 Testing Fuzzy Matcher:")
test_queries = ['asprin', 'warfrin', 'metformin', 'paracetmol', 'ibuprofn']
for query in test_queries:
    matches = fuzzy_match_drug_name(query, top_n=1)
    if matches:
        print(f"   '{query}' → {matches[0][0]} (score: {matches[0][1]:.1f})")
    else:
        print(f"   '{query}' → No matches found")

# Save matcher
with open(MODEL_DIR / 'drug_name_matcher_mongodb.pkl', 'wb') as f:
    pickle.dump(drug_matcher, f)
print(f"\n💾 Saved drug name matcher")

# ============================================================================
# STEP 5: Save Metadata
# ============================================================================
print("\n💾 STEP 5: Saving Metadata...")
print("-" * 70)

import json

metadata = {
    'training_date': datetime.now().isoformat(),
    'data_source': 'MongoDB Atlas',
    'database': 'medgraph_ai',
    'collections': list(sources_count.keys()),
    'document_counts': sources_count,
    'total_unique_drugs': len(all_drug_names),
    'char_ngrams': char_features.shape[1],
    'word_ngrams': word_features.shape[1],
    'architecture_flow': 'CSV → seed_atlas.py → MongoDB Atlas → train_drug_recognition_mongodb.py → Models'
}

with open(MODEL_DIR / 'drug_recognition_metadata_mongodb.json', 'w') as f:
    json.dump(metadata, f, indent=2)

print(f"✅ Saved metadata: drug_recognition_metadata_mongodb.json")

# ============================================================================
# STEP 6: Create Prediction Interface
# ============================================================================
print("\n🔮 STEP 6: Creating Prediction Interface...")
print("-" * 70)

predict_script = '''#!/usr/bin/env python3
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
    print("=== Drug Name Recognition Demo (MongoDB Data) ===\\n")
    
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
'''

with open(MODEL_DIR / 'recognize_drug_mongodb.py', 'w') as f:
    f.write(predict_script)

os.chmod(MODEL_DIR / 'recognize_drug_mongodb.py', 0o755)
print(f"✅ Created prediction script: recognize_drug_mongodb.py")

# ============================================================================
# FINAL SUMMARY
# ============================================================================
print("\n" + "=" * 70)
print("🎉 DRUG NAME RECOGNITION TRAINING COMPLETE (MongoDB Atlas)!")
print("=" * 70)
print(f"\n📊 Summary:")
print(f"   Data Source: MongoDB Atlas")
print(f"   Collections Used: {', '.join(sources_count.keys())}")
print(f"   Total Unique Drug Names: {len(all_drug_names):,}")
print(f"   Character N-grams: {char_features.shape[1]:,}")
print(f"   Word N-grams: {word_features.shape[1]:,}")

print(f"\n📁 Saved Files:")
print(f"   • drug_names_database_mongodb.csv")
print(f"   • drug_char_vectorizer_mongodb.pkl")
print(f"   • drug_word_vectorizer_mongodb.pkl")
print(f"   • drug_name_matcher_mongodb.pkl")
print(f"   • drug_recognition_metadata_mongodb.json")
print(f"   • recognize_drug_mongodb.py")

print(f"\n✅ Architecture Flow:")
print(f"   CSV → seed_atlas.py → MongoDB Atlas → train_drug_recognition_mongodb.py → Models")

print("\n🚀 Usage:")
print(f"   python3 backend/trained_models/recognize_drug_mongodb.py")

print("\n" + "=" * 70)
