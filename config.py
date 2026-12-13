import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "telco-churn-lineage-dm-secret-key-2026")
    DEBUG = True
    
    # Database Settings: SQLite is default for zero-friction local setup.
    # MySQL is optionally enabled when USE_MYSQL="true" via environment variable.
    USE_MYSQL = os.environ.get("USE_MYSQL", "false").lower() in ("true", "1", "yes")
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", 3306))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "root")
    DB_NAME = os.environ.get("DB_NAME", "ai_data_lineage")
    
    # SQLite Database Configuration
    ENABLE_SQLITE_FALLBACK = True
    SQLITE_DB_PATH = os.path.join(BASE_DIR, "database", "ai_data_lineage.db")
    
    # ML Model Configuration
    # Important: ibm.pkl must be provided by the team and placed inside the models/ folder
    MODEL_DIR = os.path.join(BASE_DIR, "models")
    MODEL_FILE = "ibm.pkl"
    MODEL_PATH = os.path.join(MODEL_DIR, MODEL_FILE)
    
    # Dataset Management & Upload Configuration
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "data", "uploads")
    ALLOWED_EXTENSIONS = {"csv"}
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB maximum file size
    SAMPLE_DATASET_FILE = "telco_customer_churn.csv"
    SAMPLE_DATASET_PATH = os.path.join(UPLOAD_FOLDER, SAMPLE_DATASET_FILE)
    
    # IBM Telco Customer Churn Dataset Default Expected Features
    # Teams can update this configuration when integrating their model
    EXPECTED_FEATURES = [
        {"name": "gender", "type": "categorical", "options": ["Male", "Female"], "default": "Female"},
        {"name": "SeniorCitizen", "type": "binary", "options": [0, 1], "default": 0},
        {"name": "Partner", "type": "categorical", "options": ["Yes", "No"], "default": "Yes"},
        {"name": "Dependents", "type": "categorical", "options": ["Yes", "No"], "default": "No"},
        {"name": "tenure", "type": "numeric", "default": 12, "min": 0, "max": 72},
        {"name": "PhoneService", "type": "categorical", "options": ["Yes", "No"], "default": "Yes"},
        {"name": "MultipleLines", "type": "categorical", "options": ["No", "Yes", "No phone service"], "default": "No"},
        {"name": "InternetService", "type": "categorical", "options": ["DSL", "Fiber optic", "No"], "default": "Fiber optic"},
        {"name": "OnlineSecurity", "type": "categorical", "options": ["Yes", "No", "No internet service"], "default": "No"},
        {"name": "OnlineBackup", "type": "categorical", "options": ["Yes", "No", "No internet service"], "default": "Yes"},
        {"name": "DeviceProtection", "type": "categorical", "options": ["Yes", "No", "No internet service"], "default": "No"},
        {"name": "TechSupport", "type": "categorical", "options": ["Yes", "No", "No internet service"], "default": "No"},
        {"name": "StreamingTV", "type": "categorical", "options": ["Yes", "No", "No internet service"], "default": "No"},
        {"name": "StreamingMovies", "type": "categorical", "options": ["Yes", "No", "No internet service"], "default": "No"},
        {"name": "Contract", "type": "categorical", "options": ["Month-to-month", "One year", "Two year"], "default": "Month-to-month"},
        {"name": "PaperlessBilling", "type": "categorical", "options": ["Yes", "No"], "default": "Yes"},
        {"name": "PaymentMethod", "type": "categorical", "options": [
            "Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"
        ], "default": "Electronic check"},
        {"name": "MonthlyCharges", "type": "numeric", "default": 70.35, "min": 18.0, "max": 120.0},
        {"name": "TotalCharges", "type": "numeric", "default": 840.20, "min": 18.0, "max": 9000.0}
    ]
    
    # Allowed component types
    COMPONENT_TYPES = [
        "Data Source",
        "Dataset",
        "Data Cleaning",
        "Feature Engineering",
        "Processed Dataset",
        "ML Model",
        "API",
        "Application"
    ]
