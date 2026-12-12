-- Diagnostics survive release changes, independently of a failed AI transaction.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 16) THEN
    CREATE TABLE IF NOT EXISTS ai_failures (
        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        request_id CHAR(36) NOT NULL,
        purpose ENUM('studio_generate','studio_review','coursework_generate','coursework_grade') NOT NULL,
        reason VARCHAR(64) NOT NULL,
        batch_id CHAR(36),
        slot SMALLINT UNSIGNED,
        attempt SMALLINT UNSIGNED,
        review_id CHAR(36),
        criteria VARCHAR(160) CHARACTER SET utf8mb4,
        assignment_id CHAR(36),
        code_hash BINARY(32),
        KEY (request_id),
        KEY (review_id),
        KEY (batch_id, slot, attempt),
        KEY (assignment_id, code_hash),
        KEY (created_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=ascii COLLATE=ascii_bin;

    GRANT INSERT ON `__M1_DB__`.ai_failures TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
