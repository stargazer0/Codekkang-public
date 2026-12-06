-- Version 7 is reserved for the independently staged email-link migration.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 8) THEN
    CREATE TABLE IF NOT EXISTS level_check_attempts (
        attempt_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        user_id BIGINT UNSIGNED NOT NULL,
        submission_key CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        exercise_version VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        submitted_code TEXT NOT NULL,
        passed TINYINT UNSIGNED NOT NULL,
        total TINYINT UNSIGNED NOT NULL,
        submitted_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        UNIQUE KEY (user_id, submission_key),
        KEY (user_id, attempt_id),
        FOREIGN KEY (user_id) REFERENCES users(id),
        CHECK (total > 0 AND passed <= total)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    GRANT SELECT, INSERT ON `__M1_DB__`.level_check_attempts TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
