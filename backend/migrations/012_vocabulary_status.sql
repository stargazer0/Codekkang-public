-- Existing memberships begin in the review list; applying this twice preserves later choices.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 10) THEN
    ALTER TABLE user_vocabulary
        ADD COLUMN IF NOT EXISTS status ENUM('REVIEW','MEMORIZED') NOT NULL DEFAULT 'REVIEW';
    GRANT UPDATE (status) ON `__M1_DB__`.user_vocabulary TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
