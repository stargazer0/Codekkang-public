-- Provisioner holds this connection until schema, grants and seed finish.
SET @migration_lock = CONCAT('ccle-migrations-', LEFT(SHA2(DATABASE(), 256), 48));
DELIMITER |
IF COALESCE(GET_LOCK(@migration_lock, 30), 0) <> 1 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Timed out acquiring the migration lock';
END IF|

IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 2) THEN
    CREATE TABLE IF NOT EXISTS users (
        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
        username VARCHAR(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
        password_hash VARCHAR(255) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        PRIMARY KEY (id),
        UNIQUE KEY (username)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS sessions (
        token_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        user_id BIGINT UNSIGNED NOT NULL,
        expires_at DATETIME(6) NOT NULL,
        PRIMARY KEY (token_hash),
        KEY (expires_at),
        FOREIGN KEY (user_id) REFERENCES users (id)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS project_versions (
        slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        title VARCHAR(255) NOT NULL,
        PRIMARY KEY (slug, version)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS steps (
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        step_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        title VARCHAR(255) NOT NULL,
        code TEXT NOT NULL,
        concept TEXT NOT NULL,
        hint TEXT NOT NULL,
        PRIMARY KEY (project_slug, version, step_id),
        FOREIGN KEY (project_slug, version) REFERENCES project_versions (slug, version)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS questions (
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        question_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        step_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        prompt TEXT NOT NULL,
        choices_json JSON NOT NULL,
        correct_index INT UNSIGNED NOT NULL,
        PRIMARY KEY (project_slug, version, question_id),
        FOREIGN KEY (project_slug, version, step_id) REFERENCES steps (project_slug, version, step_id),
        CHECK (JSON_TYPE(choices_json) = 'ARRAY' AND correct_index < JSON_LENGTH(choices_json))
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS assignments (
        user_id BIGINT UNSIGNED NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        PRIMARY KEY (user_id),
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (project_slug, version) REFERENCES project_versions (slug, version)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS quiz_attempts (
        user_id BIGINT UNSIGNED NOT NULL,
        submission_key CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        question_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        choice_index INT UNSIGNED NOT NULL,
        is_correct BOOLEAN NOT NULL,
        score_after INT UNSIGNED NOT NULL,
        PRIMARY KEY (user_id, submission_key),
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (project_slug, version, question_id) REFERENCES questions (project_slug, version, question_id),
        CHECK (is_correct IN (0, 1)),
        CHECK (score_after <= 100)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS step_progress (
        user_id BIGINT UNSIGNED NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        step_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        score INT UNSIGNED NOT NULL,
        PRIMARY KEY (user_id, project_slug, version, step_id),
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (project_slug, version, step_id) REFERENCES steps (project_slug, version, step_id),
        CHECK (score <= 100)
    ) ENGINE=InnoDB;

    -- These identifiers come from the validated environment of the running v1 container.
    GRANT SELECT ON `__M1_DB__`.users TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT, UPDATE, DELETE ON `__M1_DB__`.sessions TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.project_versions TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.steps TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.questions TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.assignments TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.quiz_attempts TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT, UPDATE ON `__M1_DB__`.step_progress TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
