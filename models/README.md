# Models Directory

This directory is designated for the pre-trained Machine Learning model artifact:

```
models/
└── ibm.pkl
```

## Important Notice for Evaluation Team:
1. **External Model Requirement**:
   As per project specifications, the ML model must be trained externally and placed here as `ibm.pkl`.
   The Data Lineage & Dependency Tracker application **does not** create, train, or replace this model file.

2. **How to place your model**:
   - Save your trained scikit-learn model, XGBoost model, or Pipeline using joblib or pickle:
     ```python
     import joblib
     joblib.dump(your_trained_model, "models/ibm.pkl")
     ```
   - Place `ibm.pkl` directly inside this `models/` directory:
     `models/ibm.pkl`

3. **Status Detection**:
   When the web application starts or when you visit the **ML Model** tab:
   - If `ibm.pkl` is absent, the system displays:  
     `"ML model not found. Please place ibm.pkl inside the models folder."`
   - If `ibm.pkl` is present and valid, the system displays:  
     `"Status: Loaded"` along with detected model hyperparameters and expected feature schema.
   - If an error occurs during loading, the system displays:  
     `"Status: Loading Error"` with safe diagnostic details without crashing.
