"""
Database Manager for AI Data Lineage & Dependency Tracker.
Discrete Mathematics Course Project.

Provides a unified interface for SQLite (default for friction-free local execution)
and MySQL (optional via USE_MYSQL=true environment variable).
Extended to support multiple independent pipelines per dataset, immutable version history,
diff tracking, and component change detection logging.
"""

import os
import json
import sqlite3
import pymysql
from pymysql.cursors import DictCursor
from config import Config


def compute_pipeline_diff(old_components, new_components, old_dependencies, new_dependencies):
    """
    Computes added, removed, modified, and unchanged components and dependencies.
    Matches components primarily by name (case-insensitive).
    """
    def _cname(c):
        return (c.get("component_name") or c.get("name") or "").strip()

    def _ctype(c):
        return (c.get("component_type") or c.get("type") or "").strip()

    def _cdesc(c):
        return (c.get("description") or c.get("desc") or "").strip()

    def _cstatus(c):
        return (c.get("status") or "Active").strip()

    old_comp_map = {_cname(c).lower(): c for c in old_components if _cname(c)}
    new_comp_map = {_cname(c).lower(): c for c in new_components if _cname(c)}

    added_comps = []
    modified_comps = []
    unchanged_comps = []

    for k, new_c in new_comp_map.items():
        c_name = _cname(new_c)
        c_type = _ctype(new_c)
        c_std = {
            "component_name": c_name,
            "name": c_name,
            "component_type": c_type,
            "type": c_type,
            "description": _cdesc(new_c),
            "owner": new_c.get("owner", "Data Science Team"),
            "status": _cstatus(new_c),
            "diff_status": "added"
        }
        if k not in old_comp_map:
            added_comps.append(c_std)
        else:
            old_c = old_comp_map[k]
            type_changed = _ctype(new_c) != _ctype(old_c)
            desc_changed = _cdesc(new_c) != _cdesc(old_c)
            status_changed = _cstatus(new_c) != _cstatus(old_c)

            if type_changed or desc_changed or status_changed:
                c_std["diff_status"] = "modified"
                c_std["previous_type"] = _ctype(old_c)
                c_std["previous_description"] = _cdesc(old_c)
                c_std["previous_status"] = _cstatus(old_c)
                modified_comps.append(c_std)
            else:
                c_std["diff_status"] = "unchanged"
                unchanged_comps.append(c_std)

    removed_comps = []
    for k, old_c in old_comp_map.items():
        if k not in new_comp_map:
            c_name = _cname(old_c)
            c_type = _ctype(old_c)
            c_std = {
                "component_name": c_name,
                "name": c_name,
                "component_type": c_type,
                "type": c_type,
                "description": _cdesc(old_c),
                "owner": old_c.get("owner", "Data Science Team"),
                "status": _cstatus(old_c),
                "diff_status": "removed"
            }
            removed_comps.append(c_std)

    # Helper to resolve edge endpoints as (source_name, dest_name)
    old_id_to_name = {c.get("component_id"): _cname(c).lower() for c in old_components if "component_id" in c}
    new_id_to_name = {c.get("component_id", c.get("temp_id")): _cname(c).lower() for c in new_components}

    def edge_key(dep, id_map):
        src = dep.get("source_name") or dep.get("source")
        if not src:
            src = id_map.get(dep.get("source_component_id"), str(dep.get("source_component_id", "")))
        dst = dep.get("destination_name") or dep.get("dest_name") or dep.get("destination")
        if not dst:
            dst = id_map.get(dep.get("destination_component_id"), str(dep.get("destination_component_id", "")))
        return (str(src).strip().lower(), str(dst).strip().lower())

    old_edges = {edge_key(d, old_id_to_name): d for d in old_dependencies if edge_key(d, old_id_to_name) != ("", "")}
    new_edges = {edge_key(d, new_id_to_name): d for d in new_dependencies if edge_key(d, new_id_to_name) != ("", "")}

    added_deps = []
    for k, d in new_edges.items():
        if k not in old_edges:
            d_copy = dict(d)
            d_copy["diff_status"] = "added"
            added_deps.append(d_copy)

    removed_deps = []
    for k, d in old_edges.items():
        if k not in new_edges:
            d_copy = dict(d)
            d_copy["diff_status"] = "removed"
            removed_deps.append(d_copy)

    unchanged_deps = []
    for k, d in new_edges.items():
        if k in old_edges:
            d_copy = dict(d)
            d_copy["diff_status"] = "unchanged"
            unchanged_deps.append(d_copy)

    return {
        "added_components": added_comps,
        "removed_components": removed_comps,
        "modified_components": modified_comps,
        "unchanged_components": unchanged_comps,
        "added_dependencies": added_deps,
        "removed_dependencies": removed_deps,
        "unchanged_dependencies": unchanged_deps,
        "added_count": len(added_comps),
        "removed_count": len(removed_comps),
        "modified_count": len(modified_comps),
        "unchanged_count": len(unchanged_comps),
        "deps_added_count": len(added_deps),
        "deps_removed_count": len(removed_deps),
        "deps_unchanged_count": len(unchanged_deps),
        "components": {
            "added": added_comps,
            "removed": removed_comps,
            "modified": modified_comps,
            "unchanged": unchanged_comps
        },
        "dependencies": {
            "added": added_deps,
            "removed": removed_deps,
            "unchanged": unchanged_deps
        }
    }


class DatabaseManager:
    _connection_type = "sqlite"
    _last_error = None

    @classmethod
    def get_connection(cls):
        """
        Connects to SQLite by default.
        If USE_MYSQL is enabled in environment/config, attempts MySQL first
        and gracefully falls back to SQLite on any error.
        """
        if getattr(Config, "USE_MYSQL", False):
            try:
                conn = pymysql.connect(
                    host=Config.DB_HOST,
                    port=Config.DB_PORT,
                    user=Config.DB_USER,
                    password=Config.DB_PASSWORD,
                    database=Config.DB_NAME,
                    cursorclass=DictCursor,
                    autocommit=True
                )
                cls._connection_type = "mysql"
                cls._last_error = None
                return conn, "mysql"
            except Exception as mysql_err:
                cls._last_error = str(mysql_err)
                print(f"[INFO] MySQL connection failed ({mysql_err}), falling back to SQLite.")

        # Default SQLite connection
        os.makedirs(os.path.dirname(Config.SQLITE_DB_PATH), exist_ok=True)
        sqlite_conn = sqlite3.connect(Config.SQLITE_DB_PATH)
        sqlite_conn.row_factory = sqlite3.Row
        sqlite_conn.execute("PRAGMA foreign_keys = ON")
        cls._connection_type = "sqlite"
        return sqlite_conn, "sqlite"

    @classmethod
    def get_status(cls):
        """Returns the active database engine and connection details."""
        return {
            "engine": cls._connection_type or "sqlite",
            "mysql_host": Config.DB_HOST,
            "mysql_db": Config.DB_NAME,
            "error": cls._last_error
        }

    @classmethod
    def _execute_query(cls, sql, params=(), fetch_one=False, fetch_all=False, commit=False):
        """
        Unified helper to execute SQL across SQLite and MySQL.
        Converts '?' to '%s' when executing against MySQL.
        """
        conn, db_type = cls.get_connection()
        try:
            if db_type == "mysql":
                mysql_sql = sql.replace("?", "%s")
                with conn.cursor() as cur:
                    cur.execute(mysql_sql, params)
                    if commit:
                        conn.commit()
                    if fetch_one:
                        return cur.fetchone()
                    if fetch_all:
                        return cur.fetchall()
                    return cur.lastrowid or cur.rowcount
            else:
                cur = conn.cursor()
                cur.execute(sql, params)
                if commit:
                    conn.commit()
                if fetch_one:
                    row = cur.fetchone()
                    return dict(row) if row else None
                if fetch_all:
                    return [dict(r) for r in cur.fetchall()]
                return cur.lastrowid or cur.rowcount
        finally:
            conn.close()

    @classmethod
    def init_db(cls):
        """Initializes database tables if they do not exist and applies migrations."""
        conn, db_type = cls.get_connection()
        try:
            if db_type == "mysql":
                with conn.cursor() as cur:
                    cur.execute("""
                    CREATE TABLE IF NOT EXISTS components (
                        component_id INT AUTO_INCREMENT PRIMARY KEY,
                        component_name VARCHAR(255) NOT NULL,
                        component_type VARCHAR(100) NOT NULL,
                        description TEXT,
                        owner VARCHAR(100) DEFAULT 'Data Science Team',
                        status VARCHAR(50) DEFAULT 'Active',
                        pipeline_id INT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        INDEX idx_comp_type (component_type),
                        INDEX idx_comp_pipe (pipeline_id)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                    cur.execute("""
                    CREATE TABLE IF NOT EXISTS dependencies (
                        dependency_id INT AUTO_INCREMENT PRIMARY KEY,
                        source_component_id INT NOT NULL,
                        destination_component_id INT NOT NULL,
                        description TEXT,
                        pipeline_id INT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        CONSTRAINT fk_source_comp FOREIGN KEY (source_component_id) REFERENCES components(component_id) ON DELETE CASCADE,
                        CONSTRAINT fk_dest_comp FOREIGN KEY (destination_component_id) REFERENCES components(component_id) ON DELETE CASCADE,
                        CONSTRAINT uq_source_dest UNIQUE (source_component_id, destination_component_id),
                        CONSTRAINT chk_no_self_loop CHECK (source_component_id <> destination_component_id)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                    cur.execute("""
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
                        CONSTRAINT fk_dataset_comp FOREIGN KEY (component_id) REFERENCES components(component_id) ON DELETE CASCADE
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                    cur.execute("""
                    CREATE TABLE IF NOT EXISTS pipelines (
                        pipeline_id INT AUTO_INCREMENT PRIMARY KEY,
                        dataset_id INT NOT NULL,
                        pipeline_name VARCHAR(255) NOT NULL,
                        description TEXT,
                        current_version INT DEFAULT 1,
                        status VARCHAR(50) DEFAULT 'Active',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        INDEX idx_pipe_dataset (dataset_id)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                    cur.execute("""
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
                        INDEX idx_version_pipeline (pipeline_id)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)
                    cur.execute("""
                    CREATE TABLE IF NOT EXISTS component_changes (
                        change_id INT AUTO_INCREMENT PRIMARY KEY,
                        pipeline_id INT NULL,
                        component_id INT NULL,
                        component_name VARCHAR(255) NOT NULL,
                        change_type VARCHAR(100) NOT NULL,
                        change_description TEXT,
                        review_status VARCHAR(50) DEFAULT 'Requires Review',
                        impact_summary LONGTEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        reviewed_at TIMESTAMP NULL,
                        INDEX idx_change_status (review_status)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)

                    # Column existence check for older schemas
                    try:
                        cur.execute("SHOW COLUMNS FROM components LIKE 'pipeline_id'")
                        if not cur.fetchone():
                            cur.execute("ALTER TABLE components ADD COLUMN pipeline_id INT NULL")
                    except Exception:
                        pass

                    try:
                        cur.execute("SHOW COLUMNS FROM dependencies LIKE 'pipeline_id'")
                        if not cur.fetchone():
                            cur.execute("ALTER TABLE dependencies ADD COLUMN pipeline_id INT NULL")
                    except Exception:
                        pass
            else:
                cur = conn.cursor()
                cur.execute("""
                CREATE TABLE IF NOT EXISTS components (
                    component_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    component_name TEXT NOT NULL,
                    component_type TEXT NOT NULL,
                    description TEXT,
                    owner TEXT DEFAULT 'Data Science Team',
                    status TEXT DEFAULT 'Active',
                    pipeline_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """)
                cur.execute("""
                CREATE TABLE IF NOT EXISTS dependencies (
                    dependency_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_component_id INTEGER NOT NULL,
                    destination_component_id INTEGER NOT NULL,
                    description TEXT,
                    pipeline_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (source_component_id) REFERENCES components(component_id) ON DELETE CASCADE,
                    FOREIGN KEY (destination_component_id) REFERENCES components(component_id) ON DELETE CASCADE,
                    UNIQUE (source_component_id, destination_component_id),
                    CHECK (source_component_id <> destination_component_id)
                );
                """)
                cur.execute("""
                CREATE TABLE IF NOT EXISTS datasets (
                    dataset_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    component_id INTEGER NOT NULL,
                    dataset_name TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_size_bytes INTEGER DEFAULT 0,
                    row_count INTEGER DEFAULT 0,
                    column_count INTEGER DEFAULT 0,
                    columns_list TEXT,
                    description TEXT,
                    source TEXT DEFAULT 'Kaggle',
                    version TEXT DEFAULT '1.0',
                    status TEXT DEFAULT 'Active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (component_id) REFERENCES components(component_id) ON DELETE CASCADE
                );
                """)
                cur.execute("""
                CREATE TABLE IF NOT EXISTS pipelines (
                    pipeline_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dataset_id INTEGER NOT NULL,
                    pipeline_name TEXT NOT NULL,
                    description TEXT,
                    current_version INTEGER DEFAULT 1,
                    status TEXT DEFAULT 'Active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (dataset_id) REFERENCES datasets(dataset_id) ON DELETE CASCADE
                );
                """)
                cur.execute("""
                CREATE TABLE IF NOT EXISTS pipeline_versions (
                    version_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pipeline_id INTEGER NOT NULL,
                    version_number INTEGER NOT NULL,
                    version_label TEXT DEFAULT 'v1',
                    components_snapshot TEXT NOT NULL,
                    dependencies_snapshot TEXT NOT NULL,
                    change_summary TEXT,
                    notes TEXT,
                    created_by TEXT DEFAULT 'User',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (pipeline_id) REFERENCES pipelines(pipeline_id) ON DELETE CASCADE
                );
                """)
                cur.execute("""
                CREATE TABLE IF NOT EXISTS component_changes (
                    change_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pipeline_id INTEGER,
                    component_id INTEGER,
                    component_name TEXT NOT NULL,
                    change_type TEXT NOT NULL,
                    change_description TEXT,
                    review_status TEXT DEFAULT 'Requires Review',
                    impact_summary TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    reviewed_at TIMESTAMP,
                    FOREIGN KEY (pipeline_id) REFERENCES pipelines(pipeline_id) ON DELETE SET NULL
                );
                """)

                # Check and add pipeline_id column if table existed before migration
                cur.execute("PRAGMA table_info(components)")
                comp_cols = [r["name"] if hasattr(r, "keys") else r[1] for r in cur.fetchall()]
                if "pipeline_id" not in comp_cols:
                    cur.execute("ALTER TABLE components ADD COLUMN pipeline_id INTEGER")

                cur.execute("PRAGMA table_info(dependencies)")
                dep_cols = [r["name"] if hasattr(r, "keys") else r[1] for r in cur.fetchall()]
                if "pipeline_id" not in dep_cols:
                    cur.execute("ALTER TABLE dependencies ADD COLUMN pipeline_id INTEGER")

                conn.commit()
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Component CRUD Operations (Vertices V)
    # -------------------------------------------------------------------------
    @classmethod
    def get_all_components(cls, search=None, type_filter=None, pipeline_id=None):
        query = "SELECT * FROM components WHERE 1=1"
        params = []
        if pipeline_id is not None:
            query += " AND pipeline_id = ?"
            params.append(pipeline_id)
        if search:
            query += " AND (component_name LIKE ? OR description LIKE ? OR owner LIKE ?)"
            term = f"%{search}%"
            params.extend([term, term, term])
        if type_filter and type_filter != "All":
            query += " AND component_type = ?"
            params.append(type_filter)
        query += " ORDER BY component_id ASC"
        return cls._execute_query(query, params, fetch_all=True)

    @classmethod
    def get_pipeline_components(cls, pipeline_id):
        """Returns all components associated with a specific pipeline."""
        return cls.get_all_components(pipeline_id=pipeline_id)

    @classmethod
    def get_component_by_id(cls, component_id):
        query = "SELECT * FROM components WHERE component_id = ?"
        return cls._execute_query(query, (component_id,), fetch_one=True)

    @classmethod
    def add_component(cls, name, comp_type, description="", owner="Data Science Team", status="Active", pipeline_id=None):
        if not name or not comp_type:
            raise ValueError("Component Name and Component Type are required.")
        sql = """
            INSERT INTO components (component_name, component_type, description, owner, status, pipeline_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        return cls._execute_query(
            sql,
            (name.strip(), comp_type.strip(), description.strip(), owner.strip(), status.strip(), pipeline_id),
            commit=True
        )

    @classmethod
    def update_component(cls, component_id, name, comp_type, description="", owner="Data Science Team", status="Active", pipeline_id=None):
        if not name or not comp_type:
            raise ValueError("Component Name and Component Type are required.")
        if pipeline_id is not None:
            sql = """
                UPDATE components
                SET component_name = ?, component_type = ?, description = ?, owner = ?, status = ?, pipeline_id = ?
                WHERE component_id = ?
            """
            params = (name.strip(), comp_type.strip(), description.strip(), owner.strip(), status.strip(), pipeline_id, component_id)
        else:
            sql = """
                UPDATE components
                SET component_name = ?, component_type = ?, description = ?, owner = ?, status = ?
                WHERE component_id = ?
            """
            params = (name.strip(), comp_type.strip(), description.strip(), owner.strip(), status.strip(), component_id)

        count = cls._execute_query(sql, params, commit=True)
        return count > 0

    @classmethod
    def delete_component(cls, component_id):
        sql = "DELETE FROM components WHERE component_id = ?"
        count = cls._execute_query(sql, (component_id,), commit=True)
        return count > 0

    # -------------------------------------------------------------------------
    # Dependency CRUD Operations (Directed Edges E = R)
    # -------------------------------------------------------------------------
    @classmethod
    def get_all_dependencies(cls, pipeline_id=None):
        params = []
        where_clause = "1=1"
        if pipeline_id is not None:
            where_clause = "(d.pipeline_id = ? OR (c1.pipeline_id = ? AND c2.pipeline_id = ?))"
            params = [pipeline_id, pipeline_id, pipeline_id]

        sql = f"""
            SELECT 
                d.dependency_id,
                d.source_component_id,
                d.destination_component_id,
                d.description,
                d.pipeline_id,
                d.created_at,
                c1.component_name AS source_name,
                c1.component_type AS source_type,
                c2.component_name AS destination_name,
                c2.component_type AS destination_type
            FROM dependencies d
            JOIN components c1 ON d.source_component_id = c1.component_id
            JOIN components c2 ON d.destination_component_id = c2.component_id
            WHERE {where_clause}
            ORDER BY d.dependency_id ASC
        """
        return cls._execute_query(sql, params, fetch_all=True)

    @classmethod
    def get_pipeline_dependencies(cls, pipeline_id):
        """Returns all dependencies associated with a specific pipeline."""
        return cls.get_all_dependencies(pipeline_id=pipeline_id)

    @classmethod
    def add_dependency(cls, source_id, dest_id, description="", pipeline_id=None):
        try:
            source_id = int(source_id)
            dest_id = int(dest_id)
        except (ValueError, TypeError):
            raise ValueError("Source and Destination component IDs must be integers.")

        # Rule 1: Self-loop prevention (Irreflexive relation)
        if source_id == dest_id:
            raise ValueError("Self-dependency is invalid: A component cannot depend on itself.")

        # Rule 2: Verify component existence
        source_comp = cls.get_component_by_id(source_id)
        dest_comp = cls.get_component_by_id(dest_id)
        if not source_comp:
            raise ValueError(f"Source component ID {source_id} does not exist.")
        if not dest_comp:
            raise ValueError(f"Destination component ID {dest_id} does not exist.")

        # If pipeline_id not specified, inherit from source or destination if present
        if pipeline_id is None:
            pipeline_id = source_comp.get("pipeline_id") or dest_comp.get("pipeline_id")

        # Rule 3: Check duplicate edge
        check_sql = "SELECT dependency_id FROM dependencies WHERE source_component_id = ? AND destination_component_id = ?"
        existing = cls._execute_query(check_sql, (source_id, dest_id), fetch_one=True)
        if existing:
            raise ValueError(f"Dependency already exists: '{source_comp['component_name']}' -> '{dest_comp['component_name']}'")

        insert_sql = "INSERT INTO dependencies (source_component_id, destination_component_id, description, pipeline_id) VALUES (?, ?, ?, ?)"
        return cls._execute_query(insert_sql, (source_id, dest_id, description.strip(), pipeline_id), commit=True)

    @classmethod
    def delete_dependency(cls, dependency_id):
        sql = "DELETE FROM dependencies WHERE dependency_id = ?"
        count = cls._execute_query(sql, (dependency_id,), commit=True)
        return count > 0

    @classmethod
    def get_component_dependencies(cls, component_id):
        sql = """
            SELECT d.*, c1.component_name AS source_name, c2.component_name AS destination_name
            FROM dependencies d
            JOIN components c1 ON d.source_component_id = c1.component_id
            JOIN components c2 ON d.destination_component_id = c2.component_id
            WHERE d.source_component_id = ? OR d.destination_component_id = ?
        """
        return cls._execute_query(sql, (component_id, component_id), fetch_all=True)

    # -------------------------------------------------------------------------
    # Dataset Operations
    # -------------------------------------------------------------------------
    @classmethod
    def get_all_datasets(cls, search=None, source_filter=None, status_filter=None, version_filter=None):
        query = """
            SELECT d.*, c.component_name, c.status AS component_status,
                   p.pipeline_id, p.pipeline_name, p.current_version AS pipeline_version
            FROM datasets d
            JOIN components c ON d.component_id = c.component_id
            LEFT JOIN pipelines p ON d.dataset_id = p.dataset_id
            WHERE 1=1
        """
        params = []
        if search:
            query += " AND (d.dataset_name LIKE ? OR d.description LIKE ? OR d.file_name LIKE ?)"
            term = f"%{search}%"
            params.extend([term, term, term])
        if source_filter and source_filter != "All":
            query += " AND d.source = ?"
            params.append(source_filter)
        if status_filter and status_filter != "All":
            query += " AND d.status = ?"
            params.append(status_filter)
        if version_filter and version_filter != "All":
            query += " AND d.version = ?"
            params.append(version_filter)
        query += " ORDER BY d.dataset_id DESC"
        return cls._execute_query(query, params, fetch_all=True)

    @classmethod
    def get_dataset_by_id(cls, dataset_id):
        sql = """
            SELECT d.*, c.component_name, c.status AS component_status, c.description AS component_desc,
                   p.pipeline_id, p.pipeline_name, p.current_version AS pipeline_version
            FROM datasets d
            JOIN components c ON d.component_id = c.component_id
            LEFT JOIN pipelines p ON d.dataset_id = p.dataset_id
            WHERE d.dataset_id = ?
        """
        return cls._execute_query(sql, (dataset_id,), fetch_one=True)

    @classmethod
    def get_dataset_by_component_id(cls, component_id):
        sql = "SELECT * FROM datasets WHERE component_id = ?"
        return cls._execute_query(sql, (component_id,), fetch_one=True)

    @classmethod
    def insert_dataset(cls, dataset_name, file_name="", file_path="", row_count=0, column_count=0,
                       column_names=None, summary_stats=None, description=""):
        cols_str = ",".join(column_names) if isinstance(column_names, (list, tuple)) else str(column_names or "")
        ds_id, _ = cls.add_dataset(
            name=dataset_name,
            file_name=file_name or f"{dataset_name.lower().replace(' ', '_')}.csv",
            file_path=file_path or f"uploads/{dataset_name.lower().replace(' ', '_')}.csv",
            row_count=row_count,
            col_count=column_count,
            columns_list=cols_str,
            description=description
        )
        return ds_id

    @classmethod
    def add_dataset(cls, name, file_name, file_path, file_size=0, row_count=0, col_count=0,
                    columns_list="", description="", source="Kaggle", version="1.0",
                    status="Active", existing_component_id=None):
        if not name:
            raise ValueError("Dataset Name is required.")

        cid = existing_component_id
        if not cid:
            cid = cls.add_component(
                name=name.strip(),
                comp_type="Dataset",
                description=description.strip(),
                owner="Data Engineering",
                status=status.strip()
            )

        sql = """
            INSERT INTO datasets (
                component_id, dataset_name, file_name, file_path,
                file_size_bytes, row_count, column_count, columns_list,
                description, source, version, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        ds_id = cls._execute_query(
            sql,
            (cid, name.strip(), file_name.strip(), file_path.strip(),
             file_size, row_count, col_count, columns_list.strip(),
             description.strip(), source.strip(), version.strip(), status.strip()),
            commit=True
        )
        return ds_id, cid

    @classmethod
    def update_dataset(cls, dataset_id, name, description="", source="Kaggle", version="1.0", status="Active"):
        ds = cls.get_dataset_by_id(dataset_id)
        if not ds:
            raise ValueError(f"Dataset #{dataset_id} not found.")

        cls.update_component(
            component_id=ds["component_id"],
            name=name.strip(),
            comp_type="Dataset",
            description=description.strip(),
            owner="Data Engineering",
            status=status.strip()
        )

        sql = """
            UPDATE datasets
            SET dataset_name = ?, description = ?, source = ?, version = ?, status = ?
            WHERE dataset_id = ?
        """
        count = cls._execute_query(
            sql,
            (name.strip(), description.strip(), source.strip(), version.strip(), status.strip(), dataset_id),
            commit=True
        )
        return count > 0

    @classmethod
    def delete_dataset(cls, dataset_id, force=False):
        ds = cls.get_dataset_by_id(dataset_id)
        if not ds:
            return {"deleted": False, "message": f"Dataset #{dataset_id} not found."}

        cid = ds["component_id"]
        deps = cls.get_component_dependencies(cid)
        if len(deps) > 0 and not force:
            return {
                "deleted": False,
                "has_dependencies": True,
                "dependencies_count": len(deps),
                "dependencies": deps,
                "message": f"This dataset is connected to {len(deps)} component(s) in the pipeline. Force delete required."
            }

        # Also delete any associated pipeline
        pipe = cls.get_pipeline_by_dataset_id(dataset_id)
        if pipe:
            cls.delete_pipeline(pipe["pipeline_id"])

        cls.delete_component(cid)
        return {
            "deleted": True,
            "has_dependencies": False,
            "message": "Dataset and lineage component deleted successfully."
        }

    # -------------------------------------------------------------------------
    # Pipeline Management Operations (Independent Pipeline per Dataset)
    # -------------------------------------------------------------------------
    @classmethod
    def create_pipeline(cls, dataset_id=None, pipeline_name=None, description=""):
        # Support passing create_pipeline(pipeline_name, dataset_id) or create_pipeline(dataset_id, pipeline_name)
        if isinstance(dataset_id, str):
            try:
                # If pipeline_name can be cast to int, dataset_id was actually the name
                test_did = int(pipeline_name)
                dataset_id, pipeline_name = test_did, dataset_id
            except (ValueError, TypeError):
                pass

        if not pipeline_name:
            raise ValueError("Pipeline Name is required.")
        pipeline_name = str(pipeline_name).strip()

        try:
            dataset_id = int(dataset_id)
        except (ValueError, TypeError):
            raise ValueError("Valid dataset_id is required.")

        ds = cls.get_dataset_by_id(dataset_id)
        if not ds:
            raise ValueError(f"Dataset #{dataset_id} not found.")

        # Check if pipeline already exists for this dataset
        existing = cls.get_pipeline_by_dataset_id(dataset_id)
        if existing:
            return existing["pipeline_id"]

        sql = """
            INSERT INTO pipelines (dataset_id, pipeline_name, description, current_version, status)
            VALUES (?, ?, ?, 1, 'Active')
        """
        return cls._execute_query(
            sql,
            (dataset_id, pipeline_name.strip(), description.strip()),
            commit=True
        )

    @classmethod
    def get_all_pipelines(cls, dataset_id=None):
        query = """
            SELECT p.*, d.dataset_name, d.file_name,
                   (SELECT COUNT(*) FROM components c WHERE c.pipeline_id = p.pipeline_id) AS component_count,
                   (SELECT COUNT(*) FROM pipeline_versions pv WHERE pv.pipeline_id = p.pipeline_id) AS version_count
            FROM pipelines p
            JOIN datasets d ON p.dataset_id = d.dataset_id
            WHERE 1=1
        """
        params = []
        if dataset_id is not None:
            query += " AND p.dataset_id = ?"
            params.append(dataset_id)
        query += " ORDER BY p.pipeline_id ASC"
        return cls._execute_query(query, params, fetch_all=True)

    @classmethod
    def get_pipeline_by_id(cls, pipeline_id):
        sql = """
            SELECT p.*, d.dataset_name, d.file_name, d.row_count, d.column_count,
                   (SELECT COUNT(*) FROM components c WHERE c.pipeline_id = p.pipeline_id) AS component_count,
                   (SELECT COUNT(*) FROM pipeline_versions pv WHERE pv.pipeline_id = p.pipeline_id) AS version_count
            FROM pipelines p
            JOIN datasets d ON p.dataset_id = d.dataset_id
            WHERE p.pipeline_id = ?
        """
        return cls._execute_query(sql, (pipeline_id,), fetch_one=True)

    @classmethod
    def get_pipeline_by_dataset_id(cls, dataset_id):
        sql = """
            SELECT p.*, d.dataset_name, d.file_name
            FROM pipelines p
            JOIN datasets d ON p.dataset_id = d.dataset_id
            WHERE p.dataset_id = ?
        """
        return cls._execute_query(sql, (dataset_id,), fetch_one=True)

    @classmethod
    def update_pipeline_metadata(cls, pipeline_id, name, description=None, status=None):
        pipe = cls.get_pipeline_by_id(pipeline_id)
        if not pipe:
            raise ValueError(f"Pipeline #{pipeline_id} not found.")

        new_name = name.strip() if name else pipe["pipeline_name"]
        new_desc = description.strip() if description is not None else pipe.get("description", "")
        new_status = status.strip() if status else pipe.get("status", "Active")

        sql = """
            UPDATE pipelines
            SET pipeline_name = ?, description = ?, status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE pipeline_id = ?
        """
        count = cls._execute_query(sql, (new_name, new_desc, new_status, pipeline_id), commit=True)
        return count > 0

    @classmethod
    def delete_pipeline(cls, pipeline_id):
        # 1. Delete associated dependencies
        cls._execute_query("DELETE FROM dependencies WHERE pipeline_id = ?", (pipeline_id,), commit=True)
        # 2. Delete associated components
        cls._execute_query("DELETE FROM components WHERE pipeline_id = ?", (pipeline_id,), commit=True)
        # 3. Delete versions
        cls._execute_query("DELETE FROM pipeline_versions WHERE pipeline_id = ?", (pipeline_id,), commit=True)
        # 4. Delete changes
        cls._execute_query("DELETE FROM component_changes WHERE pipeline_id = ?", (pipeline_id,), commit=True)
        # 5. Delete pipeline record
        count = cls._execute_query("DELETE FROM pipelines WHERE pipeline_id = ?", (pipeline_id,), commit=True)
        return count > 0

    # -------------------------------------------------------------------------
    # Pipeline Version History & Diff Tracking
    # -------------------------------------------------------------------------
    @classmethod
    def get_pipeline_versions(cls, pipeline_id):
        sql = """
            SELECT version_id, pipeline_id, version_number, version_label,
                   change_summary, notes, created_by, created_at
            FROM pipeline_versions
            WHERE pipeline_id = ?
            ORDER BY version_number DESC
        """
        rows = cls._execute_query(sql, (pipeline_id,), fetch_all=True)
        for r in rows:
            if r.get("change_summary"):
                try:
                    r["change_summary_parsed"] = json.loads(r["change_summary"])
                except Exception:
                    r["change_summary_parsed"] = None
        return rows

    @classmethod
    def get_pipeline_version(cls, pipeline_id, version_number):
        sql = """
            SELECT * FROM pipeline_versions
            WHERE pipeline_id = ? AND version_number = ?
        """
        row = cls._execute_query(sql, (pipeline_id, version_number), fetch_one=True)
        if row:
            try:
                row["components"] = json.loads(row["components_snapshot"])
            except Exception:
                row["components"] = []
            try:
                row["dependencies"] = json.loads(row["dependencies_snapshot"])
            except Exception:
                row["dependencies"] = []
            try:
                row["change_summary_parsed"] = json.loads(row.get("change_summary") or "{}")
            except Exception:
                row["change_summary_parsed"] = {}
        return row

    @classmethod
    def save_pipeline_version(cls, pipeline_id, components=None, dependencies=None, notes="", created_by="User", change_notes=None):
        """
        Saves a new snapshot version of the pipeline.
        Calculates diff against previous version.
        Synchronizes live components & dependencies table for this pipeline.
        Never overwrites previous snapshots.
        """
        if change_notes and not notes:
            notes = change_notes

        pipeline = cls.get_pipeline_by_id(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline #{pipeline_id} not found.")

        # If components or dependencies are None, snapshot current live DB state
        if components is None:
            live_comps = cls.get_pipeline_components(pipeline_id)
            components = [
                {
                    "component_id": c["component_id"],
                    "name": c["component_name"],
                    "type": c["component_type"],
                    "description": c.get("description", "")
                }
                for c in live_comps
            ]

        if dependencies is None:
            live_deps = cls.get_pipeline_dependencies(pipeline_id)
            dependencies = [
                {
                    "source_id": d["source_component_id"],
                    "destination_id": d["destination_component_id"],
                    "source_name": d.get("source_name", ""),
                    "destination_name": d.get("destination_name", "")
                }
                for d in live_deps
            ]

        # 1. Fetch latest version snapshot to compute diff
        existing_versions = cls.get_pipeline_versions(pipeline_id)
        if existing_versions:
            latest_meta = existing_versions[0]
            latest_full = cls.get_pipeline_version(pipeline_id, latest_meta["version_number"])
            old_comps = latest_full["components"]
            old_deps = latest_full["dependencies"]
            next_version_num = latest_meta["version_number"] + 1
        else:
            old_comps = []
            old_deps = []
            next_version_num = 1

        version_label = f"v{next_version_num}"

        # 2. Compute Diff between previous snapshot and current input
        diff = compute_pipeline_diff(old_comps, components, old_deps, dependencies)

        # 3. Insert immutable snapshot record
        insert_ver_sql = """
            INSERT INTO pipeline_versions (
                pipeline_id, version_number, version_label,
                components_snapshot, dependencies_snapshot,
                change_summary, notes, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """
        cls._execute_query(
            insert_ver_sql,
            (pipeline_id, next_version_num, version_label,
             json.dumps(components), json.dumps(dependencies),
             json.dumps(diff), notes.strip(), created_by.strip()),
            commit=True
        )

        # 4. Synchronize live components table for this pipeline
        existing_active_comps = cls.get_all_components(pipeline_id=pipeline_id)
        existing_by_name = {c["component_name"].strip().lower(): c for c in existing_active_comps}
        existing_by_id = {c["component_id"]: c for c in existing_active_comps}

        name_to_cid = {}
        kept_cids = set()

        for comp in components:
            cname = (comp.get("component_name") or comp.get("name") or "").strip()
            ctype = (comp.get("component_type") or comp.get("type") or "").strip()
            cdesc = (comp.get("description") or comp.get("desc") or "").strip()
            cowner = (comp.get("owner") or "Data Science Team").strip()
            cstatus = (comp.get("status") or "Active").strip()
            cid_in_comp = comp.get("component_id")

            cname_key = cname.lower()
            if cid_in_comp and cid_in_comp in existing_by_id:
                cid = cid_in_comp
                cls.update_component(cid, cname, ctype, cdesc, cowner, cstatus, pipeline_id=pipeline_id)
                name_to_cid[cname_key] = cid
                kept_cids.add(cid)
            elif cname_key in existing_by_name:
                cid = existing_by_name[cname_key]["component_id"]
                cls.update_component(cid, cname, ctype, cdesc, cowner, cstatus, pipeline_id=pipeline_id)
                name_to_cid[cname_key] = cid
                kept_cids.add(cid)
            else:
                cid = cls.add_component(cname, ctype, cdesc, cowner, cstatus, pipeline_id=pipeline_id)
                name_to_cid[cname_key] = cid
                kept_cids.add(cid)

        # Delete any components belonging to this pipeline that were removed
        for old_c in existing_active_comps:
            if old_c["component_id"] not in kept_cids:
                cls.delete_component(old_c["component_id"])

        # 5. Synchronize live dependencies table for this pipeline
        cls._execute_query("DELETE FROM dependencies WHERE pipeline_id = ?", (pipeline_id,), commit=True)

        for dep in dependencies:
            src_name = dep.get("source_name", "").strip().lower()
            dst_name = dep.get("destination_name", "").strip().lower()

            src_id = name_to_cid.get(src_name)
            if not src_id and "source_component_id" in dep:
                src_id = dep["source_component_id"]

            dst_id = name_to_cid.get(dst_name)
            if not dst_id and "destination_component_id" in dep:
                dst_id = dep["destination_component_id"]

            if src_id and dst_id and src_id != dst_id:
                try:
                    cls.add_dependency(src_id, dst_id, dep.get("description", ""), pipeline_id=pipeline_id)
                except ValueError:
                    pass

        # 6. Update pipeline current_version
        cls._execute_query(
            "UPDATE pipelines SET current_version = ?, updated_at = CURRENT_TIMESTAMP WHERE pipeline_id = ?",
            (next_version_num, pipeline_id),
            commit=True
        )

        return {
            "status": "success",
            "pipeline_id": pipeline_id,
            "version_number": next_version_num,
            "version_label": version_label,
            "diff": diff
        }

    @classmethod
    def compare_pipeline_versions(cls, pipeline_id, version_a_num, version_b_num):
        """
        Retrieves two saved versions of a pipeline and generates a full before/after comparison.
        Highlights added (green), removed (red), modified (yellow), and unchanged (grey).
        """
        pipeline = cls.get_pipeline_by_id(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline #{pipeline_id} not found.")

        ver_a = cls.get_pipeline_version(pipeline_id, version_a_num)
        if not ver_a:
            raise ValueError(f"Version {version_a_num} not found for Pipeline #{pipeline_id}.")

        ver_b = cls.get_pipeline_version(pipeline_id, version_b_num)
        if not ver_b:
            raise ValueError(f"Version {version_b_num} not found for Pipeline #{pipeline_id}.")

        diff = compute_pipeline_diff(
            ver_a["components"], ver_b["components"],
            ver_a["dependencies"], ver_b["dependencies"]
        )

        # Build visual node list for Version A (marking removed ones as removed, rest as unchanged/modified)
        b_names = {(c.get("component_name") or c.get("name") or "").strip().lower() for c in ver_b["components"]}
        nodes_a = []
        for ca in ver_a["components"]:
            c_copy = dict(ca)
            ca_name = (c_copy.get("component_name") or c_copy.get("name") or "").strip()
            c_copy["name"] = ca_name
            c_copy["type"] = c_copy.get("component_type") or c_copy.get("type") or "Unknown"
            if ca_name.lower() not in b_names:
                c_copy["diff_status"] = "removed"
            else:
                # check if modified
                matched = next((cb for cb in ver_b["components"] if (cb.get("component_name") or cb.get("name") or "").strip().lower() == ca_name.lower()), None)
                m_type = matched.get("component_type") or matched.get("type") if matched else None
                m_desc = (matched.get("description") or "").strip() if matched else ""
                ca_desc = (c_copy.get("description") or "").strip()
                if matched and (m_type != c_copy["type"] or m_desc != ca_desc):
                    c_copy["diff_status"] = "modified"
                else:
                    c_copy["diff_status"] = "unchanged"
            nodes_a.append(c_copy)

        # Build visual node list for Version B (marking added ones as added, modified as modified, rest unchanged)
        a_names = {(c.get("component_name") or c.get("name") or "").strip().lower() for c in ver_a["components"]}
        nodes_b = []
        for cb in ver_b["components"]:
            c_copy = dict(cb)
            cb_name = (c_copy.get("component_name") or c_copy.get("name") or "").strip()
            c_copy["name"] = cb_name
            c_copy["type"] = c_copy.get("component_type") or c_copy.get("type") or "Unknown"
            if cb_name.lower() not in a_names:
                c_copy["diff_status"] = "added"
            else:
                matched = next((ca for ca in ver_a["components"] if (ca.get("component_name") or ca.get("name") or "").strip().lower() == cb_name.lower()), None)
                m_type = matched.get("component_type") or matched.get("type") if matched else None
                m_desc = (matched.get("description") or "").strip() if matched else ""
                cb_desc = (c_copy.get("description") or "").strip()
                if matched and (m_type != c_copy["type"] or m_desc != cb_desc):
                    c_copy["diff_status"] = "modified"
                else:
                    c_copy["diff_status"] = "unchanged"
            nodes_b.append(c_copy)

        return {
            "status": "success",
            "pipeline_id": pipeline_id,
            "pipeline_name": pipeline["pipeline_name"],
            "dataset_name": pipeline["dataset_name"],
            "version_a": {
                "version_number": version_a_num,
                "version_label": ver_a.get("version_label", f"v{version_a_num}"),
                "components": nodes_a,
                "dependencies": ver_a["dependencies"],
                "notes": ver_a.get("notes", ""),
                "created_at": ver_a.get("created_at")
            },
            "version_b": {
                "version_number": version_b_num,
                "version_label": ver_b.get("version_label", f"v{version_b_num}"),
                "components": nodes_b,
                "dependencies": ver_b["dependencies"],
                "notes": ver_b.get("notes", ""),
                "created_at": ver_b.get("created_at")
            },
            "diff": diff,
            "summary": {
                "added_components": diff["added_count"],
                "removed_components": diff["removed_count"],
                "modified_components": diff["modified_count"],
                "unchanged_components": diff["unchanged_count"],
                "added_dependencies": diff["deps_added_count"],
                "removed_dependencies": diff["deps_removed_count"]
            }
        }

    # -------------------------------------------------------------------------
    # Component Change Detection Logging & Review
    # -------------------------------------------------------------------------
    @classmethod
    def log_component_change(cls, pipeline_id, component_id, component_name, change_type,
                             change_description="", impact_summary=None, review_status="Requires Review"):
        sql = """
            INSERT INTO component_changes (
                pipeline_id, component_id, component_name,
                change_type, change_description, review_status, impact_summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        summary_str = json.dumps(impact_summary) if isinstance(impact_summary, (dict, list)) else (impact_summary or "")
        return cls._execute_query(
            sql,
            (pipeline_id, component_id, component_name.strip(),
             change_type.strip(), change_description.strip(), review_status.strip(), summary_str),
            commit=True
        )

    @classmethod
    def get_recent_changes(cls, limit=10, pipeline_id=None, review_status=None):
        query = """
            SELECT ch.*, p.pipeline_name, d.dataset_name
            FROM component_changes ch
            LEFT JOIN pipelines p ON ch.pipeline_id = p.pipeline_id
            LEFT JOIN datasets d ON p.dataset_id = d.dataset_id
            WHERE 1=1
        """
        params = []
        if pipeline_id is not None:
            query += " AND ch.pipeline_id = ?"
            params.append(pipeline_id)
        if review_status:
            query += " AND ch.review_status = ?"
            params.append(review_status)
        query += " ORDER BY ch.change_id DESC LIMIT ?"
        params.append(limit)

        rows = cls._execute_query(query, params, fetch_all=True)
        for r in rows:
            if not r.get("pipeline_name"):
                r["pipeline_name"] = "Global / Customer Churn"
            if r.get("impact_summary"):
                try:
                    r["impact_summary_parsed"] = json.loads(r["impact_summary"])
                except Exception:
                    r["impact_summary_parsed"] = None
        return rows

    @classmethod
    def get_pending_changes_count(cls):
        sql = "SELECT COUNT(*) AS cnt FROM component_changes WHERE review_status IN ('Requires Review', 'Pending Review')"
        row = cls._execute_query(sql, fetch_one=True)
        return row["cnt"] if row else 0

    @classmethod
    def update_change_status(cls, change_id, review_status):
        sql = """
            UPDATE component_changes
            SET review_status = ?, reviewed_at = CURRENT_TIMESTAMP
            WHERE change_id = ?
        """
        count = cls._execute_query(sql, (review_status.strip(), change_id), commit=True)
        return count > 0

    @classmethod
    def get_dashboard_summary(cls):
        """Returns 4 key metric counts and recent changes for the clean dashboard."""
        datasets = cls.get_all_datasets()
        pipelines = cls.get_all_pipelines()
        components = cls.get_all_components()
        pending_changes = cls.get_pending_changes_count()
        recent_changes = cls.get_recent_changes(limit=8)

        return {
            "total_datasets": len(datasets),
            "total_pipelines": len(pipelines),
            "total_components": len(components),
            "changes_requiring_review": pending_changes,
            "recent_changes": recent_changes
        }

    # -------------------------------------------------------------------------
    # Exact Demo Datasets & Pipelines Seeder (Strict Requirement: Max 3 Pipelines)
    # 1. Customer Churn (v1 Before, v2 After)
    # 2. Sales Forecasting (v1 Before, v2 After)
    # 3. IoT Sensor Pipeline (v1 Only)
    # -------------------------------------------------------------------------
    @classmethod
    def seed_exact_demo_data(cls, reset=True):
        """
        Populates strictly and only the 3 required sample pipelines:
        1. Customer Churn (Before: 6 stages -> After: 7 stages with Feature Scaling)
        2. Sales Forecasting (Before: 5 stages -> After: 6 stages with Forecast API)
        3. IoT Sensor Pipeline (Single version: 5 stages)
        """
        if reset:
            cls._execute_query("DELETE FROM component_changes", commit=True)
            cls._execute_query("DELETE FROM pipeline_versions", commit=True)
            cls._execute_query("DELETE FROM dependencies", commit=True)
            cls._execute_query("DELETE FROM datasets", commit=True)
            cls._execute_query("DELETE FROM components", commit=True)
            cls._execute_query("DELETE FROM pipelines", commit=True)

        # ---------------------------------------------------------------------
        # SAMPLE 1: Customer Churn Pipeline (Before & After)
        # ---------------------------------------------------------------------
        ds1_id, comp_ds1_id = cls.add_dataset(
            name="Customer Churn Dataset",
            file_name=Config.SAMPLE_DATASET_FILE,
            file_path=Config.SAMPLE_DATASET_PATH,
            file_size=5450000,
            row_count=7043,
            col_count=21,
            columns_list="customerID, gender, SeniorCitizen, Partner, Dependents, tenure, PhoneService, MultipleLines, InternetService, OnlineSecurity, OnlineBackup, DeviceProtection, TechSupport, StreamingTV, StreamingMovies, Contract, PaperlessBilling, PaymentMethod, MonthlyCharges, TotalCharges, Churn",
            description="Customer demographic records, service subscriptions, account tenure, and churn labels.",
            source="Kaggle",
            version="1.0"
        )
        pipe1_id = cls.create_pipeline(
            dataset_id=ds1_id,
            pipeline_name="Customer Churn Pipeline",
            description="Predictive churn classification pipeline. Upgraded in v2 with automated feature scaling."
        )
        cls._execute_query("UPDATE components SET pipeline_id = ? WHERE component_id = ?", (pipe1_id, comp_ds1_id), commit=True)

        # Components for Customer Churn
        c1_clean = cls.add_component("Data Cleaning", "Data Cleaning", "Handles missing TotalCharges, imputes nulls, casts types, trims customer IDs", pipeline_id=pipe1_id)
        c1_feat = cls.add_component("Feature Engineering", "Feature Engineering", "Encodes categorical features and generates customer tenure groups", pipeline_id=pipe1_id)
        c1_scale = cls.add_component("Feature Scaling", "Feature Engineering", "StandardScaler and MinMax normalization for numerical features", pipeline_id=pipe1_id)
        c1_model = cls.add_component("ML Model", "ML Model", "Trained Random Forest churn classification estimator ibm.pkl", pipeline_id=pipe1_id)
        c1_api = cls.add_component("Prediction API", "API", "Flask REST API microservice exposing real-time /predict endpoint", pipeline_id=pipe1_id)
        c1_app = cls.add_component("Application", "Application", "CRM Retention Dashboard displaying customer churn risk scores and alert banners", pipeline_id=pipe1_id)

        # Version 1 (Before): Dataset -> Cleaning -> Features -> ML Model -> API -> Application (6 components)
        v1_churn_comps = [
            {"component_id": comp_ds1_id, "name": "Customer Churn Dataset", "type": "Dataset", "description": "Raw customer demographics and churn records"},
            {"component_id": c1_clean, "name": "Data Cleaning", "type": "Data Cleaning", "description": "Null imputation and type casting"},
            {"component_id": c1_feat, "name": "Feature Engineering", "type": "Feature Engineering", "description": "Categorical encoding and tenure groups"},
            {"component_id": c1_model, "name": "ML Model", "type": "ML Model", "description": "Random Forest churn classification estimator ibm.pkl"},
            {"component_id": c1_api, "name": "Prediction API", "type": "API", "description": "REST API endpoint /predict"},
            {"component_id": c1_app, "name": "Application", "type": "Application", "description": "CRM Retention Dashboard"}
        ]
        v1_churn_deps = [
            {"source_name": "Customer Churn Dataset", "destination_name": "Data Cleaning", "source_id": comp_ds1_id, "destination_id": c1_clean, "description": "Ingest raw records"},
            {"source_name": "Data Cleaning", "destination_name": "Feature Engineering", "source_id": c1_clean, "destination_id": c1_feat, "description": "Cleaned data for feature generation"},
            {"source_name": "Feature Engineering", "destination_name": "ML Model", "source_id": c1_feat, "destination_id": c1_model, "description": "Direct unscaled features to model"},
            {"source_name": "ML Model", "destination_name": "Prediction API", "source_id": c1_model, "destination_id": c1_api, "description": "Model weights for inference"},
            {"source_name": "Prediction API", "destination_name": "Application", "source_id": c1_api, "destination_id": c1_app, "description": "Real-time predictions to CRM"}
        ]
        cls.save_pipeline_version(
            pipeline_id=pipe1_id,
            components=v1_churn_comps,
            dependencies=v1_churn_deps,
            notes="Baseline customer churn inference pipeline v1 (before feature scaling)",
            created_by="System"
        )

        # Version 2 (After): Dataset -> Cleaning -> Features -> Feature Scaling -> ML Model -> API -> Application (7 components)
        v2_churn_comps = [
            {"component_id": comp_ds1_id, "name": "Customer Churn Dataset", "type": "Dataset", "description": "Raw customer demographics and churn records"},
            {"component_id": c1_clean, "name": "Data Cleaning", "type": "Data Cleaning", "description": "Null imputation and type casting"},
            {"component_id": c1_feat, "name": "Feature Engineering", "type": "Feature Engineering", "description": "Categorical encoding and tenure groups"},
            {"component_id": c1_scale, "name": "Feature Scaling", "type": "Feature Engineering", "description": "StandardScaler and MinMax normalization for numerical features"},
            {"component_id": c1_model, "name": "ML Model", "type": "ML Model", "description": "Random Forest churn classification estimator ibm.pkl"},
            {"component_id": c1_api, "name": "Prediction API", "type": "API", "description": "REST API endpoint /predict"},
            {"component_id": c1_app, "name": "Application", "type": "Application", "description": "CRM Retention Dashboard"}
        ]
        v2_churn_deps = [
            {"source_name": "Customer Churn Dataset", "destination_name": "Data Cleaning", "source_id": comp_ds1_id, "destination_id": c1_clean, "description": "Ingest raw records"},
            {"source_name": "Data Cleaning", "destination_name": "Feature Engineering", "source_id": c1_clean, "destination_id": c1_feat, "description": "Cleaned data for feature generation"},
            {"source_name": "Feature Engineering", "destination_name": "Feature Scaling", "source_id": c1_feat, "destination_id": c1_scale, "description": "Features to scaling transformer"},
            {"source_name": "Feature Scaling", "destination_name": "ML Model", "source_id": c1_scale, "destination_id": c1_model, "description": "Scaled feature vectors to model"},
            {"source_name": "ML Model", "destination_name": "Prediction API", "source_id": c1_model, "destination_id": c1_api, "description": "Model weights for inference"},
            {"source_name": "Prediction API", "destination_name": "Application", "source_id": c1_api, "destination_id": c1_app, "description": "Real-time predictions to CRM"}
        ]
        cls.save_pipeline_version(
            pipeline_id=pipe1_id,
            components=v2_churn_comps,
            dependencies=v2_churn_deps,
            notes="Added Feature Scaling component between Feature Engineering and ML Model (v2)",
            created_by="System"
        )
        cls._execute_query("UPDATE pipelines SET current_version = 2 WHERE pipeline_id = ?", (pipe1_id,), commit=True)

        # Ensure live dependencies table has v2 dependencies
        for d in v2_churn_deps:
            try:
                cls.add_dependency(d["source_id"], d["destination_id"], d["description"], pipeline_id=pipe1_id)
            except ValueError:
                pass

        # Log component change for Churn demonstration
        cls.log_component_change(
            pipeline_id=pipe1_id,
            component_id=c1_scale,
            component_name="Feature Scaling",
            change_type="New or removed features",
            change_description="Added Feature Scaling stage between Feature Engineering and ML Model to normalize customer tenure and charges.",
            impact_summary={
                "direct_count": 1,
                "indirect_count": 2,
                "total_affected_count": 3,
                "severity": "High",
                "affected_percentage": 50.0
            },
            review_status="Requires Review"
        )

        # ---------------------------------------------------------------------
        # SAMPLE 2: Sales Forecasting Pipeline (Before & After)
        # ---------------------------------------------------------------------
        ds2_id, comp_ds2_id = cls.add_dataset(
            name="Sales Dataset",
            file_name="sales_quarterly.csv",
            file_path="uploads/sales_quarterly.csv",
            file_size=1850000,
            row_count=15200,
            col_count=14,
            columns_list="order_id, date, region, product_category, unit_price, quantity, discount_tier, customer_segment, shipping_cost, payment_channel, store_id, sales_rep_id, gross_revenue, return_status",
            description="Multi-region retail order transactions, volume trends, discount rates, and quarterly revenue metrics.",
            source="Enterprise ERP",
            version="1.0"
        )
        pipe2_id = cls.create_pipeline(
            dataset_id=ds2_id,
            pipeline_name="Sales Forecasting Pipeline",
            description="Quarterly revenue forecasting workflow. Upgraded in v2 with real-time Forecast API."
        )
        cls._execute_query("UPDATE components SET pipeline_id = ? WHERE component_id = ?", (pipe2_id, comp_ds2_id), commit=True)

        # Components for Sales Forecasting
        c2_clean = cls.add_component("Data Cleaning", "Data Cleaning", "Sanitizes currency formats, standardizes ISO dates, and removes test orders", pipeline_id=pipe2_id)
        c2_feat = cls.add_component("Feature Engineering", "Feature Engineering", "Computes rolling 30-day regional revenues, seasonal lag features, and discount elasticity", pipeline_id=pipe2_id)
        c2_model = cls.add_component("Forecasting Model", "ML Model", "Prophet & LightGBM time-series revenue forecasting model", pipeline_id=pipe2_id)
        c2_api = cls.add_component("Forecast API", "API", "High-throughput REST API serving real-time quarterly revenue predictions", pipeline_id=pipe2_id)
        c2_dash = cls.add_component("Sales Dashboard", "Application", "Executive sales analytics dashboard and quarterly KPI display", pipeline_id=pipe2_id)

        # Version 1 (Before): Sales Dataset -> Data Cleaning -> Feature Engineering -> Forecasting Model -> Sales Dashboard (5 components)
        v1_sales_comps = [
            {"component_id": comp_ds2_id, "name": "Sales Dataset", "type": "Dataset", "description": "Raw retail order transactions and revenue metrics"},
            {"component_id": c2_clean, "name": "Data Cleaning", "type": "Data Cleaning", "description": "Sanitizes currency formats and ISO dates"},
            {"component_id": c2_feat, "name": "Feature Engineering", "type": "Feature Engineering", "description": "Rolling revenues and seasonal lag features"},
            {"component_id": c2_model, "name": "Forecasting Model", "type": "ML Model", "description": "LightGBM time-series revenue forecasting model"},
            {"component_id": c2_dash, "name": "Sales Dashboard", "type": "Application", "description": "Executive sales analytics dashboard"}
        ]
        v1_sales_deps = [
            {"source_name": "Sales Dataset", "destination_name": "Data Cleaning", "source_id": comp_ds2_id, "destination_id": c2_clean, "description": "Ingest transaction rows"},
            {"source_name": "Data Cleaning", "destination_name": "Feature Engineering", "source_id": c2_clean, "destination_id": c2_feat, "description": "Clean transactions for lag calculations"},
            {"source_name": "Feature Engineering", "destination_name": "Forecasting Model", "source_id": c2_feat, "destination_id": c2_model, "description": "Engineered series features to estimator"},
            {"source_name": "Forecasting Model", "destination_name": "Sales Dashboard", "source_id": c2_model, "destination_id": c2_dash, "description": "Direct batch file export to dashboard"}
        ]
        cls.save_pipeline_version(
            pipeline_id=pipe2_id,
            components=v1_sales_comps,
            dependencies=v1_sales_deps,
            notes="Initial sales forecasting pipeline with direct static model batch export to dashboard (v1)",
            created_by="System"
        )

        # Version 2 (After): Sales Dataset -> Data Cleaning -> Feature Engineering -> Forecasting Model -> Forecast API -> Sales Dashboard (6 components)
        v2_sales_comps = [
            {"component_id": comp_ds2_id, "name": "Sales Dataset", "type": "Dataset", "description": "Raw retail order transactions and revenue metrics"},
            {"component_id": c2_clean, "name": "Data Cleaning", "type": "Data Cleaning", "description": "Sanitizes currency formats and ISO dates"},
            {"component_id": c2_feat, "name": "Feature Engineering", "type": "Feature Engineering", "description": "Rolling revenues and seasonal lag features"},
            {"component_id": c2_model, "name": "Forecasting Model", "type": "ML Model", "description": "LightGBM time-series revenue forecasting model"},
            {"component_id": c2_api, "name": "Forecast API", "type": "API", "description": "High-throughput REST API serving real-time quarterly revenue predictions"},
            {"component_id": c2_dash, "name": "Sales Dashboard", "type": "Application", "description": "Executive sales analytics dashboard"}
        ]
        v2_sales_deps = [
            {"source_name": "Sales Dataset", "destination_name": "Data Cleaning", "source_id": comp_ds2_id, "destination_id": c2_clean, "description": "Ingest transaction rows"},
            {"source_name": "Data Cleaning", "destination_name": "Feature Engineering", "source_id": c2_clean, "destination_id": c2_feat, "description": "Clean transactions for lag calculations"},
            {"source_name": "Feature Engineering", "destination_name": "Forecasting Model", "source_id": c2_feat, "destination_id": c2_model, "description": "Engineered series features to estimator"},
            {"source_name": "Forecasting Model", "destination_name": "Forecast API", "source_id": c2_model, "destination_id": c2_api, "description": "Trained estimator integrated into API"},
            {"source_name": "Forecast API", "destination_name": "Sales Dashboard", "source_id": c2_api, "destination_id": c2_dash, "description": "Real-time forecast query endpoint for dashboard"}
        ]
        cls.save_pipeline_version(
            pipeline_id=pipe2_id,
            components=v2_sales_comps,
            dependencies=v2_sales_deps,
            notes="Integrated Forecast API microservice between Forecasting Model and Sales Dashboard (v2)",
            created_by="System"
        )
        cls._execute_query("UPDATE pipelines SET current_version = 2 WHERE pipeline_id = ?", (pipe2_id,), commit=True)

        for d in v2_sales_deps:
            try:
                cls.add_dependency(d["source_id"], d["destination_id"], d["description"], pipeline_id=pipe2_id)
            except ValueError:
                pass

        # Log component change for Sales demonstration
        cls.log_component_change(
            pipeline_id=pipe2_id,
            component_id=c2_api,
            component_name="Forecast API",
            change_type="API contract change",
            change_description="Added Forecast API microservice. Sales Dashboard updated to query real-time endpoint instead of static batch exports.",
            impact_summary={
                "direct_count": 1,
                "indirect_count": 0,
                "total_affected_count": 1,
                "severity": "Medium",
                "affected_percentage": 20.0
            },
            review_status="Requires Review"
        )

        # ---------------------------------------------------------------------
        # SAMPLE 3: IoT Sensor Pipeline (Single Example - Version 1 Only)
        # ---------------------------------------------------------------------
        ds3_id, comp_ds3_id = cls.add_dataset(
            name="IoT Sensor Dataset",
            file_name="sensor_telemetry.csv",
            file_path="uploads/sensor_telemetry.csv",
            file_size=6200000,
            row_count=50000,
            col_count=16,
            columns_list="timestamp, sensor_uuid, machine_id, vibration_x, vibration_y, vibration_z, temperature_c, acoustic_khz, pressure_bar, voltage_v, current_a, lubrication_level, rpm, error_code, maintenance_flag, operational_mode",
            description="Industrial IoT telemetry streaming readings: high-frequency vibration, thermal, acoustic, and pressure sensors.",
            source="SCADA Edge Gateway",
            version="1.0"
        )
        pipe3_id = cls.create_pipeline(
            dataset_id=ds3_id,
            pipeline_name="IoT Sensor Pipeline",
            description="Single production pipeline: industrial edge sensor telemetry, noise filtering, and unsupervised anomaly detection."
        )
        cls._execute_query("UPDATE components SET pipeline_id = ? WHERE component_id = ?", (pipe3_id, comp_ds3_id), commit=True)

        # Components for IoT Sensor Pipeline
        c3_noise = cls.add_component("Noise Removal", "Data Cleaning", "Kalman filtering and rolling outlier suppression on high-frequency sensor readings", pipeline_id=pipe3_id)
        c3_feat = cls.add_component("Feature Extraction", "Feature Engineering", "FFT spectral analysis, peak amplitude, and wave envelope extraction", pipeline_id=pipe3_id)
        c3_model = cls.add_component("Anomaly Detection Model", "ML Model", "Isolation Forest and Autoencoder unsupervised anomaly detector", pipeline_id=pipe3_id)
        c3_alert = cls.add_component("Alert System", "Application", "Real-time pager and SCADA emergency shutdown dispatch system", pipeline_id=pipe3_id)

        # Version 1 Only (5 components)
        v1_iot_comps = [
            {"component_id": comp_ds3_id, "name": "IoT Sensor Dataset", "type": "Dataset", "description": "High-frequency edge vibration, thermal, and pressure telemetry"},
            {"component_id": c3_noise, "name": "Noise Removal", "type": "Data Cleaning", "description": "Kalman filtering and rolling outlier suppression"},
            {"component_id": c3_feat, "name": "Feature Extraction", "type": "Feature Engineering", "description": "FFT spectral analysis and peak amplitude extraction"},
            {"component_id": c3_model, "name": "Anomaly Detection Model", "type": "ML Model", "description": "Isolation Forest and Autoencoder anomaly detector"},
            {"component_id": c3_alert, "name": "Alert System", "type": "Application", "description": "Real-time emergency shutdown and pager dispatch"}
        ]
        v1_iot_deps = [
            {"source_name": "IoT Sensor Dataset", "destination_name": "Noise Removal", "source_id": comp_ds3_id, "destination_id": c3_noise, "description": "Stream raw edge telemetry"},
            {"source_name": "Noise Removal", "destination_name": "Feature Extraction", "source_id": c3_noise, "destination_id": c3_feat, "description": "Filtered telemetry for FFT extraction"},
            {"source_name": "Feature Extraction", "destination_name": "Anomaly Detection Model", "source_id": c3_feat, "destination_id": c3_model, "description": "Spectral feature vectors to detector"},
            {"source_name": "Anomaly Detection Model", "destination_name": "Alert System", "source_id": c3_model, "destination_id": c3_alert, "description": "Anomaly scores to emergency pager"}
        ]
        cls.save_pipeline_version(
            pipeline_id=pipe3_id,
            components=v1_iot_comps,
            dependencies=v1_iot_deps,
            notes="Single production IoT sensor anomaly detection pipeline (v1)",
            created_by="System"
        )
        cls._execute_query("UPDATE pipelines SET current_version = 1 WHERE pipeline_id = ?", (pipe3_id,), commit=True)

        for d in v1_iot_deps:
            try:
                cls.add_dependency(d["source_id"], d["destination_id"], d["description"], pipeline_id=pipe3_id)
            except ValueError:
                pass

        return {
            "status": "success",
            "message": "Initialized strictly 3 demo pipelines: Customer Churn (v1 & v2), Sales Forecasting (v1 & v2), and IoT Sensor (v1).",
            "pipelines_count": 3,
            "components_count": len(cls.get_all_components())
        }

    @classmethod
    def load_sample_pipeline(cls):
        """Idempotent loader: ensures the 3 sample pipelines are seeded."""
        pipelines = cls.get_all_pipelines()
        if len(pipelines) != 3:
            return cls.seed_exact_demo_data(reset=True)
        return {
            "status": "success",
            "message": "Demo pipelines already seeded.",
            "pipelines_count": 3,
            "components_count": len(cls.get_all_components())
        }
