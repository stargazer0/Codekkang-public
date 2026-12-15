-- A saved empty list replaces any choices left in an older browser.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 18) THEN
    CREATE TABLE IF NOT EXISTS learner_focus_concepts (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        concepts JSON NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id),
        CHECK (JSON_TYPE(concepts) = 'ARRAY' AND JSON_LENGTH(concepts) <= 3)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

    GRANT SELECT, INSERT, UPDATE (concepts) ON `__M1_DB__`.learner_focus_concepts TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
