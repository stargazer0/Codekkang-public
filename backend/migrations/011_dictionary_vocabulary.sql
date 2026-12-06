-- A verified dictionary card is copied into the learning catalog on its first save.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 9) THEN
    GRANT INSERT (concept_id, title, description) ON `__M1_DB__`.concepts TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
