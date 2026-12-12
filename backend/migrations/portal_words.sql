-- Custom, automatically captured and admin-authored words are private learner
-- state. Public dictionary cards continue to use user_vocabulary.
CREATE TABLE IF NOT EXISTS word_cards (
    user_id BIGINT UNSIGNED NOT NULL,
    word_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    category ENUM('mine','missed','managed') NOT NULL,
    term VARCHAR(255) NOT NULL,
    meaning TEXT NOT NULL,
    note TEXT NOT NULL,
    source VARCHAR(512) NOT NULL,
    status ENUM('REVIEW','MEMORIZED') NULL,
    created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
    PRIMARY KEY (user_id, word_id),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS wrong_memos (
    user_id BIGINT UNSIGNED NOT NULL,
    note_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    memo TEXT NOT NULL,
    PRIMARY KEY (user_id, note_id),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS speech_answers (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    topic_id VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    topic_title VARCHAR(255) NOT NULL,
    transcript TEXT NOT NULL,
    duration_sec INT UNSIGNED NOT NULL,
    score TINYINT UNSIGNED NOT NULL CHECK (score <= 100),
    result_json JSON NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT (UTC_TIMESTAMP(6)),
    KEY (user_id, topic_id, id),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

GRANT SELECT, INSERT, UPDATE (status), DELETE ON `__M1_DB__`.word_cards TO '__M1_USER__'@'%';
GRANT SELECT, INSERT, UPDATE (memo) ON `__M1_DB__`.wrong_memos TO '__M1_USER__'@'%';
GRANT SELECT, INSERT ON `__M1_DB__`.speech_answers TO '__M1_USER__'@'%';
