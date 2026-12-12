-- No learner id, free-text interests or submissions in the shared exercises.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 14) THEN
    CREATE TABLE IF NOT EXISTS studio_ai_bank (
        id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
        topic VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
        learner_level ENUM('BEGINNER','INTERMEDIATE') NOT NULL,
        request_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
        operation_key VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        snapshot_json JSON NOT NULL,
        UNIQUE KEY (topic, learner_level, operation_key),
        KEY (topic, learner_level, id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS studio_ai_seen (
        user_id BIGINT UNSIGNED NOT NULL,
        request_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        PRIMARY KEY (user_id, request_id),
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (request_id) REFERENCES studio_ai_bank(request_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS studio_ai_topics (
        topic VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
        learner_level ENUM('BEGINNER','INTERMEDIATE') NOT NULL,
        next_attempt DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        PRIMARY KEY (topic, learner_level),
        KEY (next_attempt)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT ON `__M1_DB__`.studio_ai_bank TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.studio_ai_seen TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT, UPDATE (next_attempt) ON `__M1_DB__`.studio_ai_topics TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
