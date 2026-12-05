-- Continue under the database-specific migration lock. DDL is safe to rerun.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 4) THEN
    CREATE TABLE IF NOT EXISTS concepts (
        concept_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        title VARCHAR(255) NOT NULL,
        description TEXT NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS step_concepts (
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        step_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        question_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        concept_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        PRIMARY KEY (project_slug, version, step_id),
        UNIQUE (project_slug, version, question_id),
        FOREIGN KEY (project_slug, version, step_id) REFERENCES steps (project_slug, version, step_id),
        FOREIGN KEY (concept_id) REFERENCES concepts (concept_id)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS recommendation_candidates (
        level VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        PRIMARY KEY (level, project_slug),
        FOREIGN KEY (project_slug, version) REFERENCES course_projects (slug, version),
        CHECK (level IN ('beginner', 'basic', 'intermediate'))
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS learner_projects (
        user_id BIGINT UNSIGNED NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        PRIMARY KEY (user_id, project_slug, version),
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (project_slug, version) REFERENCES project_versions (slug, version)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS user_vocabulary (
        user_id BIGINT UNSIGNED NOT NULL,
        concept_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        PRIMARY KEY (user_id, concept_id),
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (concept_id) REFERENCES concepts (concept_id)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS recommendation_decisions (
        user_id BIGINT UNSIGNED NOT NULL,
        decision_key CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        rules_version VARCHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        evidence_json JSON NOT NULL,
        result_json JSON NOT NULL,
        created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        PRIMARY KEY (user_id, decision_key),
        FOREIGN KEY (user_id) REFERENCES users (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS recommendation_starts (
        user_id BIGINT UNSIGNED NOT NULL,
        decision_key CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        PRIMARY KEY (user_id, decision_key),
        FOREIGN KEY (user_id, decision_key) REFERENCES recommendation_decisions (user_id, decision_key)
    ) ENGINE=InnoDB;

    -- First add a nullable field so upgrades preserve unknown historical times.
    ALTER TABLE quiz_attempts ADD COLUMN IF NOT EXISTS attempted_at DATETIME(6) NULL DEFAULT NULL;
    ALTER TABLE project_responses ADD COLUMN IF NOT EXISTS attempted_at DATETIME(6) NULL DEFAULT NULL;
    ALTER TABLE quiz_attempts ALTER COLUMN attempted_at SET DEFAULT (UTC_TIMESTAMP(6));
    ALTER TABLE project_responses ALTER COLUMN attempted_at SET DEFAULT (UTC_TIMESTAMP(6));

    GRANT SELECT ON `__M1_DB__`.concepts TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.step_concepts TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.recommendation_candidates TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.learner_projects TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.user_vocabulary TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.recommendation_decisions TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.recommendation_starts TO '__M1_USER__'@'%';
    GRANT UPDATE (project_slug, version) ON `__M1_DB__`.assignments TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
