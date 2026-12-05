-- Continue in the connection holding the migration lock acquired by 003.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 3) THEN
    CREATE TABLE IF NOT EXISTS course_projects (
        slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        document JSON NOT NULL,
        PRIMARY KEY (slug, version),
        FOREIGN KEY (slug, version) REFERENCES project_versions (slug, version)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS placement_forms (
        version INT UNSIGNED NOT NULL PRIMARY KEY,
        document JSON NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS active_placement (
        singleton TINYINT UNSIGNED NOT NULL PRIMARY KEY CHECK (singleton = 1),
        version INT UNSIGNED NOT NULL,
        FOREIGN KEY (version) REFERENCES placement_forms (version)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS placement_drafts (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        form_version INT UNSIGNED NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (form_version) REFERENCES placement_forms (version)
    ) ENGINE=InnoDB;

    CREATE TABLE IF NOT EXISTS placement_results (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        form_version INT UNSIGNED NOT NULL,
        score INT UNSIGNED NOT NULL,
        level VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        project_version INT UNSIGNED NOT NULL,
        submission_key CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        answers_json JSON NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (form_version) REFERENCES placement_forms (version),
        FOREIGN KEY (project_slug, project_version) REFERENCES course_projects (slug, version),
        CHECK (level IN ('beginner', 'basic', 'intermediate'))
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS project_responses (
        user_id BIGINT UNSIGNED NOT NULL,
        submission_key CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        question_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        answer_json JSON NOT NULL,
        is_correct BOOLEAN NOT NULL CHECK (is_correct IN (0, 1)),
        score_after INT UNSIGNED NOT NULL CHECK (score_after <= 100),
        completed_after INT UNSIGNED NOT NULL,
        total_after INT UNSIGNED NOT NULL,
        PRIMARY KEY (user_id, submission_key),
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (project_slug, version) REFERENCES course_projects (slug, version),
        CHECK (completed_after <= total_after AND total_after > 0)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT ON `__M1_DB__`.users TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.assignments TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.course_projects TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.placement_forms TO '__M1_USER__'@'%';
    GRANT SELECT ON `__M1_DB__`.active_placement TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT, DELETE ON `__M1_DB__`.placement_drafts TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.placement_results TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.project_responses TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
