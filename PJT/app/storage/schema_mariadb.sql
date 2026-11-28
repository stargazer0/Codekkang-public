-- 코드깡 MariaDB(MySQL) 스키마
-- init_db()가 서버 시작 때 자동으로 실행한다 (CREATE TABLE IF NOT EXISTS 라서 여러 번 실행해도 안전).
-- SQLite 스키마(database.py의 init_db)와 칼럼 이름·의미를 똑같이 맞춘다.
--
-- 규칙
-- - 날짜·시각은 SQLite와 같은 ISO 문자열(VARCHAR)로 저장한다. (코드가 문자열 비교로 기간을 계산함)
-- - utf8mb4_bin: 한글·이모지 저장 + 대소문자 구분 (SQLite와 같이 'Abc'와 'abc'를 다른 아이디로 본다)
-- - JSON 값(inventory, badges 등)은 TEXT에 문자열로 저장한다.
-- - 이 파일은 ';' 로 문장을 나눠 실행하므로, 주석이나 문자열 안에 세미콜론을 쓰지 않는다.

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(40) NOT NULL,
    password_hash VARCHAR(255) NULL,
    nickname VARCHAR(40) NOT NULL,
    level INT DEFAULT 1,
    exp INT DEFAULT 0,
    streak INT DEFAULT 1,
    last_active_date VARCHAR(32) NULL,
    created_at VARCHAR(32) NULL,
    avatar_url VARCHAR(255) DEFAULT '',
    coins INT DEFAULT 50,
    inventory TEXT DEFAULT (''),
    equipped_items TEXT DEFAULT (''),
    last_attendance_date VARCHAR(32) DEFAULT '',
    streak_freezes INT DEFAULT 0,
    badges TEXT DEFAULT ('[]'),
    quest_data TEXT DEFAULT (''),
    consumables TEXT DEFAULT (''),
    booster_active INT DEFAULT 0,
    title VARCHAR(60) DEFAULT '',
    is_admin TINYINT DEFAULT 0,
    skill_level TINYINT DEFAULT 0,
    placement_score INT DEFAULT -1,
    placement_ratio DOUBLE DEFAULT 0,
    buddy_color VARCHAR(20) DEFAULT '',
    streak_lost INT DEFAULT 0,
    UNIQUE KEY idx_users_username (username),
    UNIQUE KEY idx_users_nickname (nickname)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS sessions (
    token_hash CHAR(64) PRIMARY KEY,
    user_id INT NOT NULL,
    created_at VARCHAR(32) NULL,
    expires_at VARCHAR(32) NULL,
    KEY idx_sessions_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS wrong_notes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    problem_id VARCHAR(120) NOT NULL,
    problem_title VARCHAR(255) NOT NULL,
    concept_tag VARCHAR(120) NOT NULL,
    failed_code MEDIUMTEXT NOT NULL,
    error_line INT NULL,
    error_concept VARCHAR(255) NULL,
    memo TEXT DEFAULT (''),
    is_resolved TINYINT DEFAULT 0,
    attempt_count INT DEFAULT 1,
    created_at VARCHAR(32) NULL,
    updated_at VARCHAR(32) NULL,
    `explain` TEXT DEFAULT (''),
    KEY idx_wrong_notes_user (user_id, problem_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS submissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    problem_id VARCHAR(120) NOT NULL,
    code MEDIUMTEXT NOT NULL,
    is_correct TINYINT NOT NULL,
    output MEDIUMTEXT NULL,
    created_at VARCHAR(32) NULL,
    pass_ratio DOUBLE DEFAULT 0,
    KEY idx_submissions_user (user_id, problem_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS problem_clears (
    user_id INT NOT NULL,
    problem_id VARCHAR(120) NOT NULL,
    cleared_at VARCHAR(32) NULL,
    PRIMARY KEY (user_id, problem_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS game_clears (
    user_id INT NOT NULL,
    game VARCHAR(40) NOT NULL,
    stage_id VARCHAR(120) NOT NULL,
    cleared_at VARCHAR(32) NULL,
    PRIMARY KEY (user_id, game, stage_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS hint_unlocks (
    user_id INT NOT NULL,
    scope VARCHAR(40) NOT NULL,
    target_id VARCHAR(120) NOT NULL,
    level INT NOT NULL,
    unlocked_at VARCHAR(32) NULL,
    PRIMARY KEY (user_id, scope, target_id, level)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS exp_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    amount INT NOT NULL,
    reason VARCHAR(120) NULL,
    created_at VARCHAR(32) NULL,
    KEY idx_exp_log_user (user_id, created_at),
    KEY idx_exp_log_time (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS vocab_progress (
    user_id INT NOT NULL,
    word_id VARCHAR(120) NOT NULL,
    box INT NOT NULL DEFAULT 1,
    next_review VARCHAR(32) NULL,
    known_count INT DEFAULT 0,
    unknown_count INT DEFAULT 0,
    updated_at VARCHAR(32) NULL,
    PRIMARY KEY (user_id, word_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS daily_answers (
    user_id INT NOT NULL,
    day VARCHAR(10) NOT NULL,
    idx INT NOT NULL,
    choice INT NOT NULL,
    correct TINYINT NOT NULL,
    answered_at VARCHAR(32) NULL,
    PRIMARY KEY (user_id, day, idx)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS custom_words (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    term VARCHAR(120) NOT NULL,
    meaning VARCHAR(500) NOT NULL,
    note TEXT DEFAULT (''),
    source VARCHAR(255) DEFAULT '',
    created_at VARCHAR(32) NULL,
    KEY idx_custom_words_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS project_steps (
    user_id INT NOT NULL,
    project_id VARCHAR(120) NOT NULL,
    step VARCHAR(20) NOT NULL,
    done_at VARCHAR(32) NULL,
    PRIMARY KEY (user_id, project_id, step)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS speech_log (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    topic_id VARCHAR(120) NOT NULL,
    transcript MEDIUMTEXT NOT NULL,
    score INT NOT NULL,
    engine VARCHAR(80) DEFAULT 'rule',
    created_at VARCHAR(32) NULL,
    KEY idx_speech_user (user_id, topic_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin
