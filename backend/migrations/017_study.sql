-- Applied by provision_demo under the version 15 migration lock.
ALTER TABLE placement_drafts ADD COLUMN IF NOT EXISTS issued_json JSON NULL;

CREATE TABLE IF NOT EXISTS study_profiles (
    user_id BIGINT UNSIGNED PRIMARY KEY,
    skill_level TINYINT UNSIGNED NOT NULL DEFAULT 0 CHECK (skill_level <= 3),
    exp INT UNSIGNED NOT NULL DEFAULT 0,
    streak INT UNSIGNED NOT NULL DEFAULT 0,
    streak_freezes TINYINT UNSIGNED NOT NULL DEFAULT 0 CHECK (streak_freezes <= 2),
    last_streak_date DATE NULL,
    buddy_color VARCHAR(16) NOT NULL DEFAULT '',
    title_id VARCHAR(32) NULL,
    badges JSON NOT NULL DEFAULT '[]',
    level_since BIGINT UNSIGNED NOT NULL DEFAULT 0,
    dismissed_at BIGINT UNSIGNED NOT NULL DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS study_days (
    user_id BIGINT UNSIGNED NOT NULL,
    study_date DATE NOT NULL,
    exp INT UNSIGNED NOT NULL DEFAULT 0,
    daily_count TINYINT UNSIGNED NOT NULL DEFAULT 0 CHECK (daily_count <= 3),
    design_done BOOLEAN NOT NULL DEFAULT FALSE,
    claimed BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY(user_id,study_date),
    KEY(study_date,user_id),
    FOREIGN KEY(user_id) REFERENCES users(id)
) ENGINE=InnoDB;

-- All study dates/timestamps are in Korea local time. Event IDs order equal-time submissions.
CREATE TABLE IF NOT EXISTS study_events (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    study_date DATE NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6) + INTERVAL 9 HOUR),
    kind VARCHAR(24) NOT NULL,
    menu VARCHAR(24) NOT NULL,
    ref VARCHAR(255) COLLATE utf8mb4_bin NOT NULL,
    title VARCHAR(512) NOT NULL,
    concept VARCHAR(255) NOT NULL DEFAULT '',
    correct BOOLEAN NULL,
    exp INT UNSIGNED NOT NULL DEFAULT 0,
    data JSON NOT NULL,
    KEY(user_id,kind,ref,id),
    KEY(user_id,id),
    KEY(study_date,menu),
    FOREIGN KEY(user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS study_levels (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    previous_level TINYINT UNSIGNED NOT NULL,
    level TINYINT UNSIGNED NOT NULL,
    source ENUM('self','suggestion','placement_skip') NOT NULL,
    changed_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
    FOREIGN KEY(user_id) REFERENCES users(id)
) ENGINE=InnoDB;

GRANT SELECT, INSERT, UPDATE ON `__M1_DB__`.study_profiles TO '__M1_USER__'@'%';
GRANT SELECT, INSERT, UPDATE ON `__M1_DB__`.study_days TO '__M1_USER__'@'%';
GRANT SELECT, INSERT ON `__M1_DB__`.study_events TO '__M1_USER__'@'%';
GRANT SELECT, INSERT ON `__M1_DB__`.study_levels TO '__M1_USER__'@'%';
