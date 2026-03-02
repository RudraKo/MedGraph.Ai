"""
MedGraph.AI - Drug Interaction ML Model Training (MongoDB Atlas Version)
Train machine learning models by fetching data from MongoDB Atlas database.

ARCHITECTURE:
CSV Files → ETL (seed_atlas.py) → MongoDB Atlas → This Script → ML Models
"""

import os
import sys
import pandas as pd
import numpy as np
import pickle
from datetime import datetime
from pathlib import Path
from typing import Tuple, Dict, Any

# Database
from pymongo import MongoClient
from dotenv import load_dotenv
import certifi

# ML Libraries
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, f1_score
from sklearn.feature_extraction.text import TfidfVectorizer

import warnings
warnings.filterwarnings('ignore')

# Configuration
load_dotenv()
MONGO_URI = os.getenv('MONGO_URI')
MODEL_DIR = Path(__file__).parent / "trained_models"
MODEL_DIR.mkdir(exist_ok=True)

print("=" * 70)
print("🧠 MedGraph.AI - ML Model Training (MongoDB Atlas)")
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
    
    for col in ['interactions', 'drugs']:
        count = db[col].count_documents({})
        print(f"   • {col}: {count:,} documents")
    
except Exception as e:
    print(f"❌ MongoDB connection failed: {e}")
    print("\n💡 Make sure to run seed_atlas.py first to populate the database!")
    sys.exit(1)

# ============================================================================
# STEP 1: Fetch Drug Interaction Data from MongoDB
# ============================================================================
print("\n📊 STEP 1: Fetching Drug Interaction Data from MongoDB...")
print("-" * 70)

try:
    # Fetch all interactions from MongoDB
    print("⏳ Querying 'interactions' collection...")
    interactions_cursor = db['interactions'].find({})
    interactions_list = list(interactions_cursor)
    
    if not interactions_list:
        print("❌ No interactions found in database!")
        print("   Run: python3 seed_atlas.py")
        sys.exit(1)
    
    # Convert to DataFrame
    df_ddi = pd.DataFrame(interactions_list)
    print(f"✅ Fetched {len(df_ddi):,} interactions from MongoDB")
    
    # Remove MongoDB _id field
    if '_id' in df_ddi.columns:
        df_ddi = df_ddi.drop('_id', axis=1)
    
    print(f"   Columns: {list(df_ddi.columns)}")
    
    # Standardize column names (MongoDB uses drug1_name, drug2_name)
    if 'drug1_name' in df_ddi.columns and 'drug_a' not in df_ddi.columns:
        df_ddi['drug_a'] = df_ddi['drug1_name']
        df_ddi['drug_b'] = df_ddi['drug2_name']
    
    if 'interaction_type' in df_ddi.columns and 'explanation' not in df_ddi.columns:
        df_ddi['explanation'] = df_ddi['interaction_type']
    
    print(f"   Unique Drug A: {df_ddi['drug_a'].nunique():,}")
    print(f"   Unique Drug B: {df_ddi['drug_b'].nunique():,}")
    
except Exception as e:
    print(f"❌ Error fetching data from MongoDB: {e}")
    sys.exit(1)

# Check for missing values
print(f"\n📋 Data Quality:")
print(f"   Missing values: {df_ddi.isnull().sum().sum()}")
print(f"   Duplicate rows: {df_ddi.duplicated().sum()}")

# Remove duplicates and missing values
df_ddi = df_ddi.dropna(subset=['drug_a', 'drug_b', 'explanation']).drop_duplicates()
print(f"   Clean dataset: {len(df_ddi):,} interactions")

# ============================================================================
# STEP 2: Feature Engineering
# ============================================================================
print("\n🔧 STEP 2: Feature Engineering...")
print("-" * 70)

# Combine drug names into interaction pairs
df_ddi['drug_pair'] = df_ddi['drug_a'] + ' + ' + df_ddi['drug_b']

# Map interaction types to severity levels
severity_mapping = {
    'serum concentration': 'MODERATE',
    'risk or severity': 'MODERATE',
    'metabolism': 'MODERATE',
    'excretion': 'MILD',
    'absorption': 'MILD',
    'therapeutic': 'MILD',
    'adverse': 'SEVERE',
    'toxic': 'SEVERE',
    'bleeding': 'SEVERE',
    'contraindicated': 'CONTRAINDICATED',
    'fatal': 'CONTRAINDICATED',
    'death': 'CONTRAINDICATED',
}

def map_severity(explanation):
    """Map explanation/interaction_type to severity level"""
    if pd.isna(explanation):
        return 'MODERATE'
    
    explanation_lower = str(explanation).lower()
    
    # Check for keywords
    for keyword, severity in severity_mapping.items():
        if keyword in explanation_lower:
            return severity
    
    return 'MODERATE'  # Default

df_ddi['severity'] = df_ddi['explanation'].apply(map_severity)

print(f"✅ Severity Distribution:")
severity_counts = df_ddi['severity'].value_counts()
for severity, count in severity_counts.items():
    print(f"   {severity}: {count:,} ({count/len(df_ddi)*100:.1f}%)")

# ============================================================================
# STEP 3: Text Vectorization (TF-IDF)
# ============================================================================
print("\n📝 STEP 3: Text Vectorization (TF-IDF)...")
print("-" * 70)

# Create TF-IDF features from drug names and explanations
tfidf_vectorizer = TfidfVectorizer(
    max_features=500,
    ngram_range=(1, 2),
    strip_accents='unicode',
    lowercase=True
)

# Combine drug names and explanation for richer features
df_ddi['text_features'] = (
    df_ddi['drug_a'].fillna('') + ' ' + 
    df_ddi['drug_b'].fillna('') + ' ' + 
    df_ddi['explanation'].fillna('')
)

X_tfidf = tfidf_vectorizer.fit_transform(df_ddi['text_features'])
print(f"✅ TF-IDF Features: {X_tfidf.shape}")

# Save vectorizer
with open(MODEL_DIR / 'tfidf_vectorizer.pkl', 'wb') as f:
    pickle.dump(tfidf_vectorizer, f)
print(f"💾 Saved TF-IDF vectorizer")

# ============================================================================
# STEP 4: Encode Target Variable
# ============================================================================
print("\n🎯 STEP 4: Encoding Target Variable...")
print("-" * 70)

label_encoder = LabelEncoder()
y = label_encoder.fit_transform(df_ddi['severity'])

print(f"✅ Encoded Severity Classes:")
for idx, label in enumerate(label_encoder.classes_):
    print(f"   {idx}: {label}")

# Save label encoder
with open(MODEL_DIR / 'label_encoder.pkl', 'wb') as f:
    pickle.dump(label_encoder, f)
print(f"💾 Saved Label Encoder")

# ============================================================================
# STEP 5: Train-Test Split
# ============================================================================
print("\n✂️ STEP 5: Train-Test Split...")
print("-" * 70)

X_train, X_test, y_train, y_test = train_test_split(
    X_tfidf, y, 
    test_size=0.2, 
    random_state=42, 
    stratify=y
)

print(f"✅ Training set: {X_train.shape[0]:,} samples")
print(f"✅ Test set: {X_test.shape[0]:,} samples")

# ============================================================================
# STEP 6: Train Random Forest Model
# ============================================================================
print("\n🌲 STEP 6: Training Random Forest Classifier...")
print("-" * 70)

rf_model = RandomForestClassifier(
    n_estimators=200,
    max_depth=20,
    min_samples_split=5,
    min_samples_leaf=2,
    random_state=42,
    n_jobs=-1,
    class_weight='balanced'
)

print("⏳ Training Random Forest...")
rf_model.fit(X_train, y_train)

# Evaluate
y_pred_rf = rf_model.predict(X_test)
rf_accuracy = accuracy_score(y_test, y_pred_rf)
rf_f1 = f1_score(y_test, y_pred_rf, average='weighted')

print(f"✅ Random Forest Trained!")
print(f"   Accuracy: {rf_accuracy:.4f}")
print(f"   F1 Score: {rf_f1:.4f}")

# Cross-validation
print("⏳ Running 5-fold cross-validation...")
cv_scores = cross_val_score(rf_model, X_train, y_train, cv=5, scoring='f1_weighted', n_jobs=-1)
print(f"✅ CV F1 Score: {cv_scores.mean():.4f} (+/- {cv_scores.std():.4f})")

# Save model
with open(MODEL_DIR / 'random_forest_model.pkl', 'wb') as f:
    pickle.dump(rf_model, f)
print(f"💾 Saved Random Forest model")

# ============================================================================
# STEP 7: Train Gradient Boosting Model
# ============================================================================
print("\n🚀 STEP 7: Training Gradient Boosting Classifier...")
print("-" * 70)

gb_model = GradientBoostingClassifier(
    n_estimators=150,
    learning_rate=0.1,
    max_depth=7,
    min_samples_split=5,
    min_samples_leaf=2,
    random_state=42
)

print("⏳ Training Gradient Boosting...")
gb_model.fit(X_train, y_train)

# Evaluate
y_pred_gb = gb_model.predict(X_test)
gb_accuracy = accuracy_score(y_test, y_pred_gb)
gb_f1 = f1_score(y_test, y_pred_gb, average='weighted')

print(f"✅ Gradient Boosting Trained!")
print(f"   Accuracy: {gb_accuracy:.4f}")
print(f"   F1 Score: {gb_f1:.4f}")

# Save model
with open(MODEL_DIR / 'gradient_boosting_model.pkl', 'wb') as f:
    pickle.dump(gb_model, f)
print(f"💾 Saved Gradient Boosting model")

# ============================================================================
# STEP 8: Detailed Evaluation
# ============================================================================
print("\n📊 STEP 8: Detailed Model Evaluation...")
print("-" * 70)

# Select best model
if rf_f1 >= gb_f1:
    best_model = rf_model
    best_model_name = "Random Forest"
    y_pred_best = y_pred_rf
else:
    best_model = gb_model
    best_model_name = "Gradient Boosting"
    y_pred_best = y_pred_gb

print(f"🏆 Best Model: {best_model_name}")
print()

# Classification Report
print("📋 Classification Report:")
print(classification_report(
    y_test, 
    y_pred_best, 
    target_names=label_encoder.classes_,
    digits=4
))

# Confusion Matrix
print("🔢 Confusion Matrix:")
cm = confusion_matrix(y_test, y_pred_best)
print(cm)
print()

# ============================================================================
# STEP 9: Save Final Model and Metadata
# ============================================================================
print("\n💾 STEP 9: Saving Final Model and Metadata...")
print("-" * 70)

# Save best model as production model
with open(MODEL_DIR / 'production_model.pkl', 'wb') as f:
    pickle.dump(best_model, f)

# Save metadata
metadata = {
    'training_date': datetime.now().isoformat(),
    'data_source': 'MongoDB Atlas',
    'database': 'medgraph_ai',
    'collection': 'interactions', 
    'model_type': best_model_name,
    'total_samples': len(df_ddi),
    'train_samples': X_train.shape[0],
    'test_samples': X_test.shape[0],
    'accuracy': float(accuracy_score(y_test, y_pred_best)),
    'f1_score': float(f1_score(y_test, y_pred_best, average='weighted')),
    'classes': label_encoder.classes_.tolist(),
    'tfidf_features': X_tfidf.shape[1],
    'severity_distribution': severity_counts.to_dict()
}

import json
with open(MODEL_DIR / 'model_metadata.json', 'w') as f:
    json.dump(metadata, f, indent=2)

print(f"✅ Saved production model: production_model.pkl")
print(f"✅ Saved metadata: model_metadata.json")

# ============================================================================
# FINAL SUMMARY
# ============================================================================
print("\n" + "=" * 70)
print("🎉 TRAINING COMPLETE (MongoDB Atlas Data)!")
print("=" * 70)
print(f"\n📊 Final Results:")
print(f"   Data Source: MongoDB Atlas (medgraph_ai.interactions)")
print(f"   Model Type: {best_model_name}")
print(f"   Total Training Samples: {X_train.shape[0]:,}")
print(f"   Test Accuracy: {metadata['accuracy']:.4f}")
print(f"   Test F1 Score: {metadata['f1_score']:.4f}")
print(f"   Number of Classes: {len(label_encoder.classes_)}")
print(f"\n✅ Architecture Flow:")
print(f"   CSV → seed_atlas.py → MongoDB Atlas → train_from_mongodb.py → ML Models")
print("\n" + "=" * 70)
