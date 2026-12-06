-- Run in the provisioner's existing database-specific lock.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 6) THEN
    CREATE TABLE IF NOT EXISTS coursework_assignments (
        id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        user_id BIGINT UNSIGNED NOT NULL,
        snapshot_json JSON,
        generation_token CHAR(36) CHARACTER SET ascii COLLATE ascii_bin,
        lease_until DATETIME(6),
        latest_code_hash BINARY(32),
        created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        KEY (user_id, created_at, id),
        FOREIGN KEY (user_id) REFERENCES users(id),
        CHECK ((generation_token IS NULL) = (lease_until IS NULL)),
        CHECK (snapshot_json IS NULL OR generation_token IS NULL)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS coursework_submissions (
        assignment_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        code_hash BINARY(32) NOT NULL,
        code TEXT NOT NULL,
        grading_token CHAR(36) CHARACTER SET ascii COLLATE ascii_bin,
        lease_until DATETIME(6),
        grade_json JSON,
        created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        completed_at DATETIME(6),
        PRIMARY KEY (assignment_id, code_hash),
        FOREIGN KEY (assignment_id) REFERENCES coursework_assignments(id),
        CHECK ((grading_token IS NULL) = (lease_until IS NULL)),
        CHECK ((grade_json IS NULL) = (completed_at IS NULL)),
        CHECK (grade_json IS NULL OR grading_token IS NULL)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT ON `__M1_DB__`.coursework_assignments TO '__M1_USER__'@'%';
    GRANT UPDATE (snapshot_json, generation_token, lease_until, latest_code_hash)
        ON `__M1_DB__`.coursework_assignments TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.coursework_submissions TO '__M1_USER__'@'%';
    GRANT UPDATE (grading_token, lease_until, grade_json, completed_at)
        ON `__M1_DB__`.coursework_submissions TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
