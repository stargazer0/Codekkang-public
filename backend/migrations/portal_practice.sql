CREATE TABLE IF NOT EXISTS practice_hints (
        user_id BIGINT UNSIGNED NOT NULL,
        task_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        hint_level TINYINT UNSIGNED NOT NULL CHECK (hint_level IN (1, 2)),
        PRIMARY KEY (user_id, task_id, hint_level),
        FOREIGN KEY (user_id) REFERENCES users(id)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS practice_projects (
        user_id BIGINT UNSIGNED NOT NULL,
        project_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        topic_json JSON NOT NULL,
        steps_json JSON NOT NULL,
        updated_at DATETIME(6) NOT NULL,
        PRIMARY KEY (user_id, project_id),
        FOREIGN KEY (user_id) REFERENCES users(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT ON `__M1_DB__`.practice_hints TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT, UPDATE (steps_json, topic_json, updated_at)
        ON `__M1_DB__`.practice_projects TO '__M1_USER__'@'%';
