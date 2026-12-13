import os
import pickle
import joblib
import pandas as pd
from flask import Blueprint, render_template, request, jsonify, redirect
from config import Config

model_bp = Blueprint("model", __name__)

def inspect_model():
    """
    Safely inspects models/ibm.pkl without modifying or retraining anything.
    Returns status: 'Loaded', 'Not Found', or 'Loading Error'.
    """
    model_path = Config.MODEL_PATH
    if not os.path.exists(model_path):
        return {
            "status": "Not Found",
            "message": "ML model not found. Please place ibm.pkl inside the models folder.",
            "path": model_path,
            "filename": Config.MODEL_FILE,
            "details": None,
            "features_config": Config.EXPECTED_FEATURES
        }

    try:
        # Try loading with joblib first, then standard pickle
        try:
            loaded_obj = joblib.load(model_path)
        except Exception:
            with open(model_path, "rb") as f:
                loaded_obj = pickle.load(f)

        details = {
            "class_name": type(loaded_obj).__name__,
            "module": type(loaded_obj).__module__,
            "has_predict": hasattr(loaded_obj, "predict"),
            "has_predict_proba": hasattr(loaded_obj, "predict_proba"),
            "file_size_bytes": os.path.getsize(model_path)
        }

        # Check if scikit-learn features are recorded on the estimator
        if hasattr(loaded_obj, "feature_names_in_"):
            details["feature_names_in"] = list(loaded_obj.feature_names_in_)
        if hasattr(loaded_obj, "n_features_in_"):
            details["n_features_in"] = int(loaded_obj.n_features_in_)

        return {
            "status": "Loaded",
            "message": "Model 'ibm.pkl' loaded and verified successfully.",
            "path": model_path,
            "filename": Config.MODEL_FILE,
            "details": details,
            "features_config": Config.EXPECTED_FEATURES
        }
    except Exception as e:
        return {
            "status": "Loading Error",
            "message": f"Error loading ibm.pkl: {str(e)}",
            "path": model_path,
            "filename": Config.MODEL_FILE,
            "details": None,
            "features_config": Config.EXPECTED_FEATURES
        }

@model_bp.route("/model", methods=["GET"])
def model_page():
    """Redirects to unified Components & Dependencies page (Artifacts tab)."""
    return redirect("/components#model")

@model_bp.route("/api/model/status", methods=["GET"])
def get_model_status_api():
    info = inspect_model()
    return jsonify(info), 200

@model_bp.route("/api/model/predict", methods=["POST"])
def predict_api():
    """
    Prediction API endpoint wrapping the external ibm.pkl model.
    Does NOT train or modify the model. Accepts JSON feature dictionary.
    """
    info = inspect_model()
    if info["status"] != "Loaded":
        return jsonify({
            "status": "error",
            "message": info["message"],
            "model_status": info["status"]
        }), 400

    data = request.get_json() or {}
    features_input = data.get("features", data)

    try:
        # Load the model object
        try:
            model = joblib.load(Config.MODEL_PATH)
        except Exception:
            with open(Config.MODEL_PATH, "rb") as f:
                model = pickle.load(f)

        # Build DataFrame from inputs
        if isinstance(features_input, dict):
            df_input = pd.DataFrame([features_input])
        elif isinstance(features_input, list):
            df_input = pd.DataFrame(features_input)
        else:
            return jsonify({
                "status": "error",
                "message": "Features input must be a JSON object or array of objects."
            }), 400

        # Execute prediction safely
        prediction = model.predict(df_input)
        result = {
            "prediction": int(prediction[0]) if hasattr(prediction[0], "__int__") else str(prediction[0]),
            "prediction_label": "Churn (Yes)" if str(prediction[0]) in ["1", "Yes", "True"] else "No Churn (Stayed)"
        }

        if hasattr(model, "predict_proba"):
            try:
                probabilities = model.predict_proba(df_input)
                result["probabilities"] = {
                    "stay_probability": round(float(probabilities[0][0]), 4),
                    "churn_probability": round(float(probabilities[0][1]), 4)
                }
            except Exception:
                pass

        return jsonify({
            "status": "success",
            "input_features": features_input,
            "result": result
        }), 200

    except Exception as err:
        return jsonify({
            "status": "error",
            "message": f"Inference failed with ibm.pkl: {str(err)}",
            "hint": "Ensure the input features match the exact preprocessing required by your trained model pipeline."
        }), 400
