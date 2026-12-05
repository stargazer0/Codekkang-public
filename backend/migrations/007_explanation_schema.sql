-- Run under the provisioner's named lock.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 5) THEN
    CREATE TABLE IF NOT EXISTS explanation_attempts (
        id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        user_id BIGINT UNSIGNED NOT NULL,
        submission_key CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        step_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        question_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        answer TEXT NOT NULL,
        task_json JSON NOT NULL,
        status ENUM('received','grading','retryable','completed') NOT NULL DEFAULT 'received',
        grading_token CHAR(36) CHARACTER SET ascii COLLATE ascii_bin,
        lease_until DATETIME(6),
        error_code VARCHAR(32),
        score INT UNSIGNED,
        max_score INT UNSIGNED NOT NULL,
        result_json JSON,
        completed_at DATETIME(6),
        created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        UNIQUE KEY (user_id, submission_key),
        KEY (user_id, project_slug, version, question_id, created_at),
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (project_slug, version, step_id) REFERENCES steps (project_slug, version, step_id),
        CHECK (score <= max_score AND max_score > 0),
        CHECK ((status = 'completed') = (score IS NOT NULL AND result_json IS NOT NULL AND completed_at IS NOT NULL))
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT ON `__M1_DB__`.explanation_attempts TO '__M1_USER__'@'%';
    GRANT UPDATE (status, grading_token, lease_until, error_code, score, result_json, completed_at)
        ON `__M1_DB__`.explanation_attempts TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
