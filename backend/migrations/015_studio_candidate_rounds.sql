-- Private Studio snapshots stay out of the project stores until revealed.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 13) THEN
    CREATE TABLE IF NOT EXISTS studio_candidate_pools (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        pool_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        interest VARCHAR(200) NOT NULL,
        learner_level ENUM('BEGINNER','INTERMEDIATE') NOT NULL,
        fallback_json JSON,
        ai_json JSON,
        job_status ENUM('queued','running','ready','failed') NOT NULL DEFAULT 'queued',
        lease_token CHAR(36) CHARACTER SET ascii COLLATE ascii_bin,
        lease_until DATETIME(6),
        queued_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        KEY (job_status, queued_at, user_id),
        FOREIGN KEY (user_id) REFERENCES users(id),
        CHECK ((job_status = 'running') = (lease_token IS NOT NULL)),
        CHECK ((lease_token IS NULL) = (lease_until IS NULL))
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS studio_candidate_rounds (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        round_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        interest VARCHAR(200) NOT NULL,
        learner_level ENUM('BEGINNER','INTERMEDIATE') NOT NULL,
        visible_json JSON NOT NULL,
        reserves_json JSON NOT NULL,
        discarded_json JSON NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT, DELETE ON `__M1_DB__`.studio_candidate_pools TO '__M1_USER__'@'%';
    GRANT UPDATE (pool_id, interest, learner_level, fallback_json, ai_json, job_status, lease_token, lease_until,
                  queued_at) ON `__M1_DB__`.studio_candidate_pools TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.studio_candidate_rounds TO '__M1_USER__'@'%';
    GRANT UPDATE (round_id, interest, learner_level, visible_json, reserves_json, discarded_json)
        ON `__M1_DB__`.studio_candidate_rounds TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
