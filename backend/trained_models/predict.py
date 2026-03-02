
"""
Quick Prediction Script for Trained Model
"""
import pickle
from pathlib import Path

def predict_interaction_severity(drug1_name: str, drug2_name: str, interaction_type: str = ""):
    """Predict severity of drug interaction"""
    
    model_dir = Path(__file__).parent
    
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
