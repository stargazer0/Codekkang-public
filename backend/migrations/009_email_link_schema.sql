-- Authenticate using the legacy user ID throughout the email-link rollout.
DELIMITER |
IF NOT EXISTS (SELECT 1 FROM schema_migrations WHERE version = 7) THEN
    CREATE TABLE IF NOT EXISTS email_link_challenges (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        email VARCHAR(255) NOT NULL,
        token_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        requested_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        expires_at DATETIME(6) NOT NULL,
        UNIQUE KEY (token_hash),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

    CREATE TABLE IF NOT EXISTS account_email_links (
        user_id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
        codegang_user_id BIGINT UNSIGNED NOT NULL,
        email VARCHAR(255) NOT NULL,
        verified_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
        UNIQUE KEY (codegang_user_id),
        UNIQUE KEY (email),
        FOREIGN KEY (user_id) REFERENCES users(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

    GRANT SELECT, INSERT, DELETE ON `__M1_DB__`.email_link_challenges TO '__M1_USER__'@'%';
    GRANT UPDATE (email, token_hash, requested_at, expires_at)
        ON `__M1_DB__`.email_link_challenges TO '__M1_USER__'@'%';
    GRANT SELECT, INSERT ON `__M1_DB__`.account_email_links TO '__M1_USER__'@'%';
END IF|
DELIMITER ;
