-- Keep learner shelf removals in both Studio storage modes without erasing progress.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 17) THEN
    CREATE TABLE IF NOT EXISTS studio_shelf_removed (
        studio_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        removed_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        FOREIGN KEY (studio_id) REFERENCES studio_projects(id)
    ) ENGINE=InnoDB;

    GRANT SELECT, INSERT ON `__M1_DB__`.studio_shelf_removed TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
