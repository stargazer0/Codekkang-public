-- Existing logins keep their identity. An operator explicitly grants the first administrator role.
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS nickname VARCHAR(32) NULL,
    ADD COLUMN IF NOT EXISTS role ENUM('user','admin') NOT NULL DEFAULT 'user',
    ADD COLUMN IF NOT EXISTS created_at DATETIME(6) NULL,
    ADD COLUMN IF NOT EXISTS status ENUM('active','suspended','deleted') NOT NULL DEFAULT 'active',
    ADD COLUMN IF NOT EXISTS suspension_until DATE NULL,
    ADD COLUMN IF NOT EXISTS suspension_reason VARCHAR(200) NULL,
    ADD COLUMN IF NOT EXISTS suspended_by VARCHAR(128) NULL,
    ADD COLUMN IF NOT EXISTS suspended_at DATETIME(6) NULL,
    ADD UNIQUE INDEX IF NOT EXISTS uq_user_nickname (nickname);

CREATE TABLE IF NOT EXISTS admin_audit_log (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    actor_id BIGINT UNSIGNED NOT NULL,
    actor VARCHAR(128) NOT NULL,
    target_user_id BIGINT UNSIGNED NULL,
    target VARCHAR(128) NOT NULL,
    action VARCHAR(32) NOT NULL,
    detail VARCHAR(500) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
    KEY (target_user_id, id),
    FOREIGN KEY (actor_id) REFERENCES users(id),
    FOREIGN KEY (target_user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS studio_hidden (
    studio_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
    reason VARCHAR(200) NOT NULL,
    hidden_by VARCHAR(128) NOT NULL,
    hidden_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
    FOREIGN KEY (studio_id) REFERENCES studio_projects(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- NULL document marks a retired built-in item without changing licensed source files.
CREATE TABLE IF NOT EXISTS admin_content (
    kind ENUM('concepts','quiz','placement','rubrics') NOT NULL,
    item_id VARCHAR(128) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    document JSON NULL,
    edited_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (kind, item_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

GRANT UPDATE (username, password_hash, nickname, role, status, suspension_until, suspension_reason,
              suspended_by, suspended_at) ON `__M1_DB__`.users TO '__M1_USER__'@'%';
GRANT SELECT, INSERT ON `__M1_DB__`.admin_audit_log TO '__M1_USER__'@'%';
GRANT SELECT, INSERT, DELETE ON `__M1_DB__`.studio_hidden TO '__M1_USER__'@'%';
GRANT SELECT, INSERT, UPDATE ON `__M1_DB__`.admin_content TO '__M1_USER__'@'%';
