-- Per-learner preferences and immutable, privately assigned project editions.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 11) THEN
    CREATE TABLE IF NOT EXISTS user_project_interests (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        interest VARCHAR(200) NULL,
        FOREIGN KEY (user_id) REFERENCES users (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    CREATE TABLE IF NOT EXISTS interest_projects (
        user_id BIGINT UNSIGNED NOT NULL,
        project_slug VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        version INT UNSIGNED NOT NULL,
        interest VARCHAR(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
        sequence_no INT UNSIGNED NOT NULL,
        level ENUM('BEGINNER','INTERMEDIATE') NOT NULL,
        PRIMARY KEY (project_slug, version),
        UNIQUE KEY (user_id, sequence_no),
        KEY (user_id, interest, level),
        FOREIGN KEY (user_id) REFERENCES users (id),
        FOREIGN KEY (project_slug, version) REFERENCES course_projects (slug, version)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT, UPDATE (interest) ON `__M1_DB__`.user_project_interests TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.interest_projects TO '__M1_USER__'@'%';
    GRANT INSERT (slug, version, title) ON `__M1_DB__`.project_versions TO '__M1_USER__'@'%';
    GRANT INSERT (slug, version, document) ON `__M1_DB__`.course_projects TO '__M1_USER__'@'%';
    GRANT INSERT (project_slug, version, step_id, title, code, concept, hint) ON `__M1_DB__`.steps TO '__M1_USER__'@'%';
    GRANT INSERT (project_slug, version, step_id, question_id, concept_id) ON `__M1_DB__`.step_concepts TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
