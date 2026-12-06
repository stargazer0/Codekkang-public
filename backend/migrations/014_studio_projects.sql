-- Private, frozen AI proposals have their own progress and never replace a course assignment.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 12) THEN
    CREATE TABLE IF NOT EXISTS studio_generation_state (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        lease_token CHAR(36) CHARACTER SET ascii COLLATE ascii_bin,
        lease_until DATETIME(6),
        FOREIGN KEY (user_id) REFERENCES users(id),
        CHECK ((lease_token IS NULL) = (lease_until IS NULL))
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS studio_projects (
        id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        user_id BIGINT UNSIGNED NOT NULL,
        request_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        position_no SMALLINT UNSIGNED NOT NULL,
        interest VARCHAR(200) NOT NULL,
        status ENUM('candidate','saved','active','completed') NOT NULL DEFAULT 'candidate',
        snapshot_json JSON NOT NULL,
        progress_json JSON NOT NULL,
        final_output_json JSON,
        created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        UNIQUE KEY (user_id, request_id, position_no),
        KEY (user_id, created_at, id),
        FOREIGN KEY (user_id) REFERENCES users(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT ON `__M1_DB__`.studio_generation_state TO '__M1_USER__'@'%';
    GRANT UPDATE (lease_token, lease_until) ON `__M1_DB__`.studio_generation_state TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.studio_projects TO '__M1_USER__'@'%';
    GRANT UPDATE (status, progress_json, final_output_json) ON `__M1_DB__`.studio_projects TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
