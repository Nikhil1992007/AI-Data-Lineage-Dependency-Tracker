-- =========================================================================
-- AI Data Lineage & Dependency Tracker - Database Schema
-- Course: Discrete Mathematics (Mid-Sem Project)
-- Database Engine: MySQL 8.0+
-- Database Name: ai_data_lineage
-- =========================================================================

-- Create Database
CREATE DATABASE IF NOT EXISTS ai_data_lineage
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE ai_data_lineage;

-- -------------------------------------------------------------------------
-- Table: components (Represents the Vertex Set V in Graph G = (V, E))
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS components (
    component_id INT AUTO_INCREMENT PRIMARY KEY,
    component_name VARCHAR(255) NOT NULL,
    component_type ENUM(
        'Data Source',
        'Dataset',
        'Data Cleaning',
        'Feature Engineering',
        'Processed Dataset',
        'ML Model',
        'API',
        'Application'
    ) NOT NULL,
    description TEXT,
    owner VARCHAR(100) DEFAULT 'Data Science Team',
    status VARCHAR(50) DEFAULT 'Active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_component_type (component_type),
    INDEX idx_component_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -------------------------------------------------------------------------
-- Table: dependencies (Represents the Directed Edges E in Graph G = (V, E))
-- Binary Relation R on V: (source, destination) in R
-- Meaning: "destination directly depends on source" (source -> destination)
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dependencies (
    dependency_id INT AUTO_INCREMENT PRIMARY KEY,
    source_component_id INT NOT NULL,
    destination_component_id INT NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Foreign keys enforcing referential integrity
    CONSTRAINT fk_source_component
        FOREIGN KEY (source_component_id)
        REFERENCES components(component_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
        
    CONSTRAINT fk_destination_component
        FOREIGN KEY (destination_component_id)
        REFERENCES components(component_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
        
    -- Prevent duplicate dependency between same pair of nodes
    CONSTRAINT uq_source_destination
        UNIQUE (source_component_id, destination_component_id),
        
    -- Prevent self-dependency (A component cannot depend on itself)
    CONSTRAINT chk_no_self_dependency
        CHECK (source_component_id <> destination_component_id),
        
    INDEX idx_source (source_component_id),
    INDEX idx_dest (destination_component_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -------------------------------------------------------------------------
-- Table: datasets (Dataset Management & Tracking - Option B Normalized Link)
-- Links 1-to-1 with components table where component_type = 'Dataset'
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS datasets (
    dataset_id INT AUTO_INCREMENT PRIMARY KEY,
    component_id INT NOT NULL,
    dataset_name VARCHAR(255) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_size_bytes BIGINT DEFAULT 0,
    row_count INT DEFAULT 0,
    column_count INT DEFAULT 0,
    columns_list TEXT,
    description TEXT,
    source VARCHAR(100) DEFAULT 'Kaggle',
    version VARCHAR(50) DEFAULT '1.0',
    status VARCHAR(50) DEFAULT 'Active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    CONSTRAINT fk_dataset_component
        FOREIGN KEY (component_id)
        REFERENCES components(component_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
        
    INDEX idx_dataset_name (dataset_name),
    INDEX idx_dataset_source (source),
    INDEX idx_dataset_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -------------------------------------------------------------------------
-- Table: pipelines (Independent Pipeline per Dataset)
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pipelines (
    pipeline_id INT AUTO_INCREMENT PRIMARY KEY,
    dataset_id INT NOT NULL,
    pipeline_name VARCHAR(255) NOT NULL,
    description TEXT,
    current_version INT DEFAULT 1,
    status VARCHAR(50) DEFAULT 'Active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    CONSTRAINT fk_pipeline_dataset
        FOREIGN KEY (dataset_id)
        REFERENCES datasets(dataset_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
        
    INDEX idx_pipeline_dataset (dataset_id),
    INDEX idx_pipeline_name (pipeline_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -------------------------------------------------------------------------
-- Table: pipeline_versions (Immutable Snapshot History & Diffs)
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pipeline_versions (
    version_id INT AUTO_INCREMENT PRIMARY KEY,
    pipeline_id INT NOT NULL,
    version_number INT NOT NULL,
    version_label VARCHAR(50) DEFAULT 'v1',
    components_snapshot LONGTEXT NOT NULL,
    dependencies_snapshot LONGTEXT NOT NULL,
    change_summary LONGTEXT,
    notes TEXT,
    created_by VARCHAR(100) DEFAULT 'User',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT fk_version_pipeline
        FOREIGN KEY (pipeline_id)
        REFERENCES pipelines(pipeline_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
        
    UNIQUE KEY uq_pipeline_version (pipeline_id, version_number),
    INDEX idx_version_pipeline (pipeline_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -------------------------------------------------------------------------
-- Table: component_changes (Change Detection & Review Tracking)
-- -------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS component_changes (
    change_id INT AUTO_INCREMENT PRIMARY KEY,
    pipeline_id INT,
    component_id INT,
    component_name VARCHAR(255) NOT NULL,
    change_type VARCHAR(100) NOT NULL,
    change_description TEXT,
    review_status VARCHAR(50) DEFAULT 'Requires Review',
    impact_summary LONGTEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TIMESTAMP NULL,
    
    CONSTRAINT fk_change_pipeline
        FOREIGN KEY (pipeline_id)
        REFERENCES pipelines(pipeline_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,
        
    INDEX idx_change_status (review_status),
    INDEX idx_change_pipeline (pipeline_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -------------------------------------------------------------------------
-- Optional Sample Pipeline Insertion
-- Corresponds to the IBM Telco Customer Churn Pipeline
-- (This can also be loaded dynamically via the Web UI "Load Sample Pipeline" button)
-- -------------------------------------------------------------------------
/*
INSERT INTO components (component_name, component_type, description, owner, status) VALUES
('IBM Telco Customer Churn Dataset', 'Dataset', 'Raw customer churn demographic and service records from Kaggle', 'Data Ops', 'Active'),
('Data Cleaning', 'Data Cleaning', 'Handles missing TotalCharges, trims whitespace, standardizes categorical encodings', 'Data Engineer', 'Active'),
('Feature Engineering', 'Feature Engineering', 'Encodes contract types, normalizes tenure and monthly charges, produces engineered tensors', 'ML Engineer', 'Active'),
('Processed Churn Dataset', 'Processed Dataset', 'Cleaned, scaled, and split feature matrix ready for model consumption', 'Data Ops', 'Active'),
('ibm.pkl', 'ML Model', 'Pretrained external machine learning model for churn classification', 'ML Team', 'Active'),
('Prediction API', 'API', 'REST API microservice exposing churn inference endpoints', 'Backend Team', 'Active'),
('Customer Application', 'Application', 'Enterprise retention dashboard and CRM application consuming predictions', 'Product Team', 'Active');

-- Dependencies: source -> destination means destination depends on source
-- IBM Dataset -> Data Cleaning -> Feature Engineering -> Processed Dataset -> ibm.pkl -> Prediction API -> Customer Application
INSERT INTO dependencies (source_component_id, destination_component_id, description) VALUES
(1, 2, 'Data Cleaning consumes raw Kaggle Telco Churn dataset'),
(2, 3, 'Feature Engineering consumes sanitized records'),
(3, 4, 'Processed Churn Dataset is materialized from feature transformations'),
(4, 5, 'ibm.pkl model consumes processed features for inference'),
(5, 6, 'Prediction API wraps ibm.pkl model inferences'),
(6, 7, 'Customer Application displays churn likelihood from Prediction API');
*/
