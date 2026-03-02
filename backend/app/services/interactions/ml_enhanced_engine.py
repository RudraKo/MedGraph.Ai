"""
MedGraph.AI - ML-Enhanced Interaction Service
Integrates trained ML models into the interaction engine for enhanced predictions.
"""

from typing import List, Dict, Any
import pickle
from pathlib import Path
import numpy as np

from app.services.interactions.models import SeverityLevel, InteractionRecord
from app.services.interactions.interaction_engine import InteractionEngine

class MLEnhancedInteractionEngine(InteractionEngine):
    """
    Enhanced interaction engine that combines rule-based and ML predictions
    """
    
    def __init__(self, scoring_strategy=None, use_ml=True):
        super().__init__(scoring_strategy)
        self.use_ml = use_ml
        self.ml_model = None
        self.tfidf_vectorizer = None
        self.label_encoder = None
        self.drug_name_matcher = None
        
        if use_ml:
            self._load_ml_models()
    
    def _load_ml_models(self):
        """Load trained ML models"""
        model_dir = Path(__file__).parent.parent.parent / "trained_models"
        
        try:
            # Load interaction severity model
            with open(model_dir / 'production_model.pkl', 'rb') as f:
                self.ml_model = pickle.load(f)
            with open(model_dir / 'tfidf_vectorizer.pkl', 'rb') as f:
                self.tfidf_vectorizer = pickle.load(f)
            with open(model_dir / 'label_encoder.pkl', 'rb') as f:
                self.label_encoder = pickle.load(f)
            
            # Load drug name matcher
            with open(model_dir / 'drug_name_matcher.pkl', 'rb') as f:
                self.drug_name_matcher = pickle.load(f)
            
            print("✅ ML models loaded successfully")
        except FileNotFoundError as e:
            print(f"⚠️  ML models not found: {e}")
            print("   Run: python3 backend/train_interaction_model.py")
            print("   Run: python3 backend/train_drug_recognition.py")
            self.use_ml = False
        except Exception as e:
            print(f"⚠️  Error loading ML models: {e}")
            self.use_ml = False
    
    def normalize_drug_names(self, drug_names: List[str]) -> List[str]:
        """
        Normalize and correct drug names using fuzzy matching
        """
        if not self.use_ml or not self.drug_name_matcher:
            return [name.strip().upper() for name in drug_names]
        
        normalized_names = []
        for name in drug_names:
            # Try to match the drug name
            matches = self.drug_name_matcher.match(name, top_n=1, min_score=70)
            if matches:
                normalized_names.append(matches[0][0].upper())
            else:
                # Fallback to original name
                normalized_names.append(name.strip().upper())
        
        return normalized_names
    
    def predict_interaction_severity(
        self, 
        drug1: str, 
        drug2: str, 
        interaction_description: str = ""
    ) -> Dict[str, Any]:
        """
        Predict interaction severity using ML model
        Returns prediction with confidence scores
        """
        if not self.use_ml or not self.ml_model:
            return {
                'severity': 'MODERATE',
                'confidence': 0.5,
                'method': 'rule-based'
            }
        
        try:
            # Prepare input
            text_input = f"{drug1} {drug2} {interaction_description}"
            X = self.tfidf_vectorizer.transform([text_input])
            
            # Predict
            prediction = self.ml_model.predict(X)[0]
            probabilities = self.ml_model.predict_proba(X)[0]
            
            severity = self.label_encoder.inverse_transform([prediction])[0]
            confidence = probabilities[prediction]
            
            return {
                'severity': severity,
                'confidence': float(confidence),
                'probabilities': {
                    self.label_encoder.classes_[i]: float(p) 
                    for i, p in enumerate(probabilities)
                },
                'method': 'ml-enhanced'
            }
        except Exception as e:
            print(f"⚠️  ML prediction failed: {e}")
            return {
                'severity': 'MODERATE',
                'confidence': 0.5,
                'method': 'fallback'
            }
    
    def analyze_prescription_enhanced(
        self, 
        prescribed_drugs: List[str], 
        db_records: List[InteractionRecord]
    ) -> Dict[str, Any]:
        """
        Enhanced prescription analysis with ML predictions
        """
        # First, normalize drug names
        normalized_drugs = self.normalize_drug_names(prescribed_drugs)
        
        # Get rule-based analysis
        result = self.analyze_prescription(normalized_drugs, db_records)
        
        # Enhance with ML predictions
        if self.use_ml and result['interactions']:
            ml_predictions = []
            for interaction in result['interactions']:
                ml_pred = self.predict_interaction_severity(
                    interaction['drug_a'],
                    interaction['drug_b'],
                    interaction['explanation']
                )
                ml_predictions.append(ml_pred)
            
            result['ml_predictions'] = ml_predictions
            result['ml_enabled'] = True
        else:
            result['ml_enabled'] = False
        
        return result


def get_ml_enhanced_engine():
    """Factory function to create ML-enhanced engine"""
    return MLEnhancedInteractionEngine(use_ml=True)


# ============================================================================
# Standalone Testing
# ============================================================================
if __name__ == "__main__":
    print("=" * 70)
    print("🧪 Testing ML-Enhanced Interaction Engine")
    print("=" * 70)
    
    engine = MLEnhancedInteractionEngine(use_ml=True)
    
    # Test 1: Drug name normalization
    print("\n📝 Test 1: Drug Name Normalization")
    print("-" * 70)
    test_names = ["asprin", "warfrin", "ibuprofn", "METFORMIN"]
    normalized = engine.normalize_drug_names(test_names)
    for original, norm in zip(test_names, normalized):
        print(f"   {original:15s} → {norm}")
    
    # Test 2: Severity prediction
    print("\n🎯 Test 2: Interaction Severity Prediction")
    print("-" * 70)
    test_interactions = [
        ("Warfarin", "Aspirin", "bleeding risk increased"),
        ("Metformin", "Insulin", "hypoglycemia risk"),
        ("Lisinopril", "Potassium", "hyperkalemia risk")
    ]
    
    for drug1, drug2, desc in test_interactions:
        pred = engine.predict_interaction_severity(drug1, drug2, desc)
        print(f"   {drug1} + {drug2}:")
        print(f"      Severity: {pred['severity']}")
        print(f"      Confidence: {pred['confidence']:.2%}")
        print(f"      Method: {pred['method']}")
    
    print("\n" + "=" * 70)
    print("✅ Testing Complete!")
    print("=" * 70)
