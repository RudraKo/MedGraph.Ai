"""
MedGraph.AI - Drug Interaction ML Model Training
Train machine learning models on drug interaction data for enhanced prediction.
"""

import os
import sys
import pandas as pd
import numpy as np
import pickle
from datetime import datetime
from pathlib import Path
from typing import Tuple, Dict, Any

# ML Libraries
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, f1_score
from sklearn.feature_extraction.text import TfidfVectorizer

import warnings
warnings.filterwarnings('ignore')

# Configuration
DATA_DIR = Path(__file__).parent.parent / "Data"
MODEL_DIR = Path(__file__).parent / "trained_models"
MODEL_DIR.mkdir(exist_ok=True)

print("=" * 70)
print("🧠 MedGraph.AI - ML Model Training Pipeline")
print("=" * 70)
print(f"📅 Training Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"📁 Data Directory: {DATA_DIR}")
print(f"💾 Model Directory: {MODEL_DIR}")
print()

# ============================================================================
# STEP 1: Load and Prepare Drug Interaction Data
# ============================================================================
print("📊 STEP 1: Loading Drug Interaction Dataset...")
print("-" * 70)

try:
    df_ddi = pd.read_csv(DATA_DIR / "DDI_data.csv")
    print(f"✅ Loaded DDI_data.csv: {len(df_ddi):,} interactions")
    print(f"   Columns: {list(df_ddi.columns)}")
    print(f"   Unique Drug 1: {df_ddi['drug1_name'].nunique():,}")
    print(f"   Unique Drug 2: {df_ddi['drug2_name'].nunique():,}")
except Exception as e:
    print(f"❌ Error loading DDI data: {e}")
    sys.exit(1)

# Check for missing values
print(f"\n📋 Data Quality:")
print(f"   Missing values: {df_ddi.isnull().sum().sum()}")
print(f"   Duplicate rows: {df_ddi.duplicated().sum()}")

# Remove duplicates and missing values
df_ddi = df_ddi.dropna().drop_duplicates()
print(f"   Clean dataset: {len(df_ddi):,} interactions")

# ============================================================================
# STEP 2: Feature Engineering
# ============================================================================
print("\n🔧 STEP 2: Feature Engineering...")
print("-" * 70)

# Combine drug names into interaction pairs
df_ddi['drug_pair'] = df_ddi['drug1_name'] + ' + ' + df_ddi['drug2_name']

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

def map_severity(interaction_type):
    """Map interaction type to severity level using keyword matching"""
    if pd.isna(interaction_type):
        return 'MODERATE'
    
    interaction_type_lower = str(interaction_type).lower()
    
    # Check for keywords
    for keyword, severity in severity_mapping.items():
        if keyword in interaction_type_lower:
            return severity
    
    return 'MODERATE'  # Default

df_ddi['severity'] = df_ddi['interaction_type'].apply(map_severity)

print(f"✅ Severity Distribution:")
severity_counts = df_ddi['severity'].value_counts()
for severity, count in severity_counts.items():
    print(f"   {severity}: {count:,} ({count/len(df_ddi)*100:.1f}%)")

# ============================================================================
# STEP 3: Text Vectorization (TF-IDF)
# ============================================================================
print("\n📝 STEP 3: Text Vectorization (TF-IDF)...")
print("-" * 70)

# Create TF-IDF features from drug names and interaction types
tfidf_vectorizer = TfidfVectorizer(
    max_features=500,
    ngram_range=(1, 2),
    strip_accents='unicode',
    lowercase=True
)

# Combine drug names and interaction type for richer features
df_ddi['text_features'] = (
    df_ddi['drug1_name'].fillna('') + ' ' + 
    df_ddi['drug2_name'].fillna('') + ' ' + 
    df_ddi['interaction_type'].fillna('')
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

# Feature Importance (for Random Forest)
if best_model_name == "Random Forest":
    print("📊 Top 10 Most Important Features:")
    feature_names = tfidf_vectorizer.get_feature_names_out()
    importances = best_model.feature_importances_
    indices = np.argsort(importances)[-10:][::-1]
    
    for i, idx in enumerate(indices, 1):
        print(f"   {i}. {feature_names[idx]}: {importances[idx]:.4f}")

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
# STEP 10: Create Prediction Function
# ============================================================================
print("\n🔮 STEP 10: Creating Prediction Interface...")
print("-" * 70)

# Save a simple prediction script
prediction_code = '''
"""
Quick Prediction Script for Trained Model
"""
import pickle
from pathlib import Path

def predict_interaction_severity(drug1_name: str, drug2_name: str, interaction_type: str = ""):
    """Predict severity of drug interaction"""
    
    model_dir = Path(__file__).parent / "trained_models"
    
    # Load models
    with open(model_dir / "production_model.pkl", "rb") as f:
        model = pickle.load(f)
    with open(model_dir / "tfidf_vectorizer.pkl", "rb") as f:
        vectorizer = pickle.load(f)
    with open(model_dir / "label_encoder.pkl", "rb") as f:
        encoder = pickle.load(f)
    
    # Prepare input
    text_input = f"{drug1_name} {drug2_name} {interaction_type}"
    X = vectorizer.transform([text_input])
    
    # Predict
    prediction = model.predict(X)[0]
    probability = model.predict_proba(X)[0]
    
    severity = encoder.inverse_transform([prediction])[0]
    confidence = probability[prediction]
    
    return {
        "severity": severity,
        "confidence": float(confidence),
        "probabilities": {
            encoder.classes_[i]: float(p) 
            for i, p in enumerate(probability)
        }
    }

# Example usage
if __name__ == "__main__":
    result = predict_interaction_severity("Warfarin", "Aspirin", "bleeding risk")
    print(f"Predicted Severity: {result['severity']}")
    print(f"Confidence: {result['confidence']:.2%}")
    print(f"All Probabilities: {result['probabilities']}")
'''

with open(MODEL_DIR / 'predict.py', 'w') as f:
    f.write(prediction_code)

print(f"✅ Created prediction script: predict.py")

# ============================================================================
# FINAL SUMMARY
# ============================================================================
print("\n" + "=" * 70)
print("🎉 TRAINING COMPLETE!")
print("=" * 70)
print(f"\n📊 Final Results:")
print(f"   Model Type: {best_model_name}")
print(f"   Total Training Samples: {X_train.shape[0]:,}")
print(f"   Test Accuracy: {metadata['accuracy']:.4f}")
print(f"   Test F1 Score: {metadata['f1_score']:.4f}")
print(f"   Number of Classes: {len(label_encoder.classes_)}")
print(f"\n📁 Saved Files:")
print(f"   • {MODEL_DIR}/production_model.pkl")
print(f"   • {MODEL_DIR}/random_forest_model.pkl")
print(f"   • {MODEL_DIR}/gradient_boosting_model.pkl")
print(f"   • {MODEL_DIR}/tfidf_vectorizer.pkl")
print(f"   • {MODEL_DIR}/label_encoder.pkl")
print(f"   • {MODEL_DIR}/model_metadata.json")
print(f"   • {MODEL_DIR}/predict.py")
print(f"\n🚀 Next Steps:")
print(f"   1. Test predictions: python3 backend/trained_models/predict.py")
print(f"   2. Integrate into API: Import predict_interaction_severity()")
print(f"   3. Monitor performance and retrain periodically")
print("\n" + "=" * 70)
