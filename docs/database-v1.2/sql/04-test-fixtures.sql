-- 코드깡 설계 검증용 가상 데이터 · MariaDB 11.4
-- codegang_test가 없는 별도 테스트 인스턴스에서 실행한다. 이 파일만으로 19개 테이블과 예시 데이터를 만든다.
-- 설계 Q1~Q14의 업무 시나리오에 사용한다. 시나리오용 사용자 번호는 1~6이며 로그인 수단은 제공하지 않는다.
-- CLI의 기본 오류 중단 모드로 실행한다. 테스트 DB가 이미 존재하면 첫 CREATE DATABASE에서 중지한다.
SET NAMES utf8mb4;
CREATE DATABASE codegang_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE codegang_test;

CREATE TABLE users (
  user_id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '회원 번호',
  email             VARCHAR(255)    NOT NULL COMMENT '로그인 이메일',
  password_hash     VARCHAR(255)    NULL     COMMENT 'bcrypt 해시. 소셜 전용 가입자는 NULL',
  nickname          VARCHAR(30)     NOT NULL COMMENT '화면에 보이는 이름',
  role              ENUM('LEARNER','ADMIN') NOT NULL DEFAULT 'LEARNER' COMMENT '학습자 / 관리자',
  level             ENUM('BEGINNER','INTERMEDIATE','ADVANCED') NULL
                    COMMENT '수준: 초급/중급/고급. 수준 선택 전이면 NULL',
  level_test_taken  BOOLEAN         NOT NULL DEFAULT FALSE COMMENT '수준 테스트 응시 여부(T/F)',
  has_interest      BOOLEAN         NOT NULL DEFAULT FALSE COMMENT '관심사 유무(T/F)',
  interest_text     VARCHAR(200)    NULL     COMMENT '관심사 텍스트. 없으면 문제 생성 시 랜덤 주제',
  current_streak    INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '현재 연속 학습일',
  longest_streak    INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '최장 연속 학습일',
  last_study_date   DATE            NULL     COMMENT '마지막 학습 날짜(연속 학습일 계산용)',
  status            ENUM('ACTIVE','SUSPENDED','WITHDRAWN') NOT NULL DEFAULT 'ACTIVE' COMMENT '계정 상태',
  last_login_at     DATETIME        NULL,
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uk_users_email (email),
  CONSTRAINT ck_users_interest CHECK (has_interest = FALSE OR interest_text IS NOT NULL)
) ENGINE=InnoDB COMMENT='회원(학습자·관리자) + AI 프롬프트용 학습자 정보';

CREATE TABLE social_accounts (
  social_id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id           BIGINT UNSIGNED NOT NULL,
  provider          ENUM('GOOGLE','NAVER') NOT NULL COMMENT '소셜 로그인 제공자(구글·네이버)',
  provider_user_id  VARCHAR(255)    NOT NULL COMMENT '제공자가 주는 고유 ID(sub)',
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (social_id),
  UNIQUE KEY uk_social_provider_uid (provider, provider_user_id),
  UNIQUE KEY uk_social_user_provider (user_id, provider),
  CONSTRAINT fk_social_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='소셜 로그인 연결 (회원 1명이 여러 제공자 연결 가능)';

CREATE TABLE level_test_questions (
  question_id       INT UNSIGNED    NOT NULL AUTO_INCREMENT,
  question_text     TEXT            NOT NULL COMMENT '문항',
  choices           JSON            NOT NULL COMMENT '보기 목록 예: ["A","B","C","D"]',
  answer_index      TINYINT UNSIGNED NOT NULL COMMENT '정답 보기 번호(0부터)',
  target_level      ENUM('BEGINNER','INTERMEDIATE','ADVANCED') NOT NULL COMMENT '이 문항이 가리는 수준',
  sort_order        SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  is_active         BOOLEAN         NOT NULL DEFAULT TRUE COMMENT '출제 여부(관리자가 끔/켬)',
  created_by        BIGINT UNSIGNED NULL     COMMENT '등록한 관리자',
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (question_id),
  CONSTRAINT fk_ltq_admin FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE SET NULL,
  CONSTRAINT ck_ltq_choices CHECK (JSON_VALID(choices))
) ENGINE=InnoDB COMMENT='수준 테스트 문항(관리자 관리, 객관식 3문항 내외 출제)';

CREATE TABLE level_change_logs (
  log_id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id           BIGINT UNSIGNED NOT NULL,
  from_level        ENUM('BEGINNER','INTERMEDIATE','ADVANCED') NULL COMMENT '처음 설정이면 NULL',
  to_level          ENUM('BEGINNER','INTERMEDIATE','ADVANCED') NOT NULL,
  source            ENUM('TEST','SELF','AI_SUGGESTION') NOT NULL COMMENT '수준 테스트 / 직접 선택 / AI 제안 수락',
  test_score        TINYINT UNSIGNED NULL COMMENT 'source=TEST일 때 맞힌 개수',
  changed_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (log_id),
  KEY idx_lcl_user (user_id, changed_at),
  CONSTRAINT fk_lcl_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='수준 변경 이력 (테스트 결과도 여기에 기록)';

CREATE TABLE level_suggestions (
  suggestion_id     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id           BIGINT UNSIGNED NOT NULL,
  current_level     ENUM('BEGINNER','INTERMEDIATE','ADVANCED') NOT NULL,
  suggested_level   ENUM('BEGINNER','INTERMEDIATE','ADVANCED') NOT NULL,
  reason            VARCHAR(500)    NULL COMMENT 'AI가 제안한 이유 (예: 최근 10문제 정답률 90%)',
  status            ENUM('PENDING','ACCEPTED','REJECTED') NOT NULL DEFAULT 'PENDING',
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  responded_at      DATETIME        NULL,
  PRIMARY KEY (suggestion_id),
  KEY idx_ls_user_status (user_id, status),
  CONSTRAINT fk_ls_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='AI 난이도 조정 제안';

CREATE TABLE concepts (
  concept_id        INT UNSIGNED    NOT NULL AUTO_INCREMENT,
  name              VARCHAR(100)    NOT NULL COMMENT '개념 이름 예: 원형 큐',
  category          ENUM('DATA_STRUCTURE','ALGORITHM','PYTHON','ETC') NOT NULL DEFAULT 'ETC',
  summary           VARCHAR(300)    NOT NULL COMMENT '카드 앞면 한 줄 설명',
  description       TEXT            NOT NULL COMMENT '카드 뒷면 자세한 설명',
  example_code      TEXT            NULL     COMMENT '파이썬 예시 코드',
  source            ENUM('BASIC','AI') NOT NULL DEFAULT 'BASIC' COMMENT '미리 등록한 기본 개념 / AI가 생성한 개념',
  is_verified       BOOLEAN         NOT NULL DEFAULT TRUE COMMENT 'AI 생성 개념은 FALSE로 들어가고 관리자가 검수',
  created_by        BIGINT UNSIGNED NULL     COMMENT 'AI 생성을 일으킨 학습자 또는 등록한 관리자',
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (concept_id),
  UNIQUE KEY uk_concepts_name (name),
  KEY idx_concepts_category (category),
  CONSTRAINT fk_concepts_creator FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB COMMENT='개념 사전(모든 회원이 공유). 단어장 카드의 원본';

CREATE TABLE user_vocab (
  user_id           BIGINT UNSIGNED NOT NULL,
  concept_id        INT UNSIGNED    NOT NULL,
  status            ENUM('REVIEW','MEMORIZED') NOT NULL DEFAULT 'REVIEW' COMMENT '다시 보기 / 외웠어요',
  added_from        ENUM('MANUAL','PROJECT','QUIZ') NOT NULL DEFAULT 'MANUAL' COMMENT '어디서 추가했는지',
  review_count      INT UNSIGNED    NOT NULL DEFAULT 0,
  added_at          DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_reviewed_at  DATETIME        NULL,
  PRIMARY KEY (user_id, concept_id),
  KEY idx_vocab_user_status (user_id, status),
  CONSTRAINT fk_vocab_user    FOREIGN KEY (user_id)    REFERENCES users(user_id)       ON DELETE CASCADE,
  CONSTRAINT fk_vocab_concept FOREIGN KEY (concept_id) REFERENCES concepts(concept_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='내 단어장 (회원 ↔ 개념 연결)';

CREATE TABLE user_weak_concepts (
  user_id           BIGINT UNSIGNED NOT NULL,
  concept_id        INT UNSIGNED    NOT NULL,
  wrong_count       INT UNSIGNED    NOT NULL DEFAULT 1 COMMENT '틀린 횟수',
  is_resolved       BOOLEAN         NOT NULL DEFAULT FALSE COMMENT '이후 맞혀서 해결됐는지',
  first_wrong_at    DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_wrong_at     DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, concept_id),
  KEY idx_weak_user_resolved (user_id, is_resolved),
  CONSTRAINT fk_weak_user    FOREIGN KEY (user_id)    REFERENCES users(user_id)       ON DELETE CASCADE,
  CONSTRAINT fk_weak_concept FOREIGN KEY (concept_id) REFERENCES concepts(concept_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='학습자가 틀린 개념 (문제 생성 프롬프트 입력)';

CREATE TABLE projects (
  project_id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  source            ENUM('POOL','AI') NOT NULL DEFAULT 'AI' COMMENT 'POOL 미리 저장(즉시 제공) / AI 백그라운드 맞춤 생성',
  created_for       BIGINT UNSIGNED NULL     COMMENT 'AI 맞춤 생성을 요청한 학습자. POOL이면 NULL',
  title             VARCHAR(150)    NULL     COMMENT '예: 지하철 길찾기 앱 (생성 완료 후 채움)',
  topic             VARCHAR(200)    NOT NULL COMMENT '생성에 쓴 주제(관심사 또는 랜덤 주제)',
  is_random_topic   BOOLEAN         NOT NULL DEFAULT FALSE COMMENT '관심사가 없어 랜덤 주제를 썼는지',
  level             ENUM('BEGINNER','INTERMEDIATE','ADVANCED') NOT NULL COMMENT '대상 수준(초급/중급/고급)',
  language          VARCHAR(20)     NOT NULL DEFAULT 'python',
  overview          TEXT            NULL     COMMENT '프로젝트 전체 설명(큰 그림)',
  full_code         MEDIUMTEXT      NULL     COMMENT '완성된 전체 코드(고급은 모범 답안)',
  prompt_input      JSON            NULL     COMMENT '문제 생성 프롬프트에 넣은 값 스냅샷(수준·관심사·틀린 개념)',
  status            ENUM('GENERATING','READY','FAILED') NOT NULL DEFAULT 'GENERATING' COMMENT '생성 중 / 제공 가능 / 생성 실패',
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  ready_at          DATETIME        NULL     COMMENT '생성·검증이 끝나 READY가 된 시각',
  PRIMARY KEY (project_id),
  KEY idx_projects_pick (source, level, status) COMMENT '5초 안에 POOL 프로젝트 고르기',
  KEY idx_projects_for (created_for, status) COMMENT '내 맞춤 프로젝트 중 READY 찾기',
  CONSTRAINT fk_projects_for FOREIGN KEY (created_for) REFERENCES users(user_id) ON DELETE SET NULL,
  CONSTRAINT ck_projects_prompt CHECK (prompt_input IS NULL OR JSON_VALID(prompt_input))
) ENGINE=InnoDB COMMENT='탑다운 프로젝트(공용). POOL 미리 저장본 + AI 백그라운드 생성본';

CREATE TABLE user_projects (
  user_project_id   BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id           BIGINT UNSIGNED NOT NULL,
  project_id        BIGINT UNSIGNED NOT NULL,
  status            ENUM('IN_PROGRESS','COMPLETED','ABANDONED') NOT NULL DEFAULT 'IN_PROGRESS',
  current_step      SMALLINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '학습자가 보고 있는 단계(진행 저장)',
  started_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at      DATETIME        NULL,
  PRIMARY KEY (user_project_id),
  UNIQUE KEY uk_up_user_project (user_id, project_id) COMMENT '같은 프로젝트를 두 번 배정하지 않음',
  KEY idx_up_user_status (user_id, status),
  CONSTRAINT fk_up_user    FOREIGN KEY (user_id)    REFERENCES users(user_id)       ON DELETE CASCADE,
  CONSTRAINT fk_up_project FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='학습자별 프로젝트 배정·진행 (한 프로젝트를 여러 학습자가 따로 진행)';

CREATE TABLE project_steps (
  step_id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  project_id        BIGINT UNSIGNED NOT NULL,
  step_no           SMALLINT UNSIGNED NOT NULL COMMENT '1, 2, 3 ... 순서',
  title             VARCHAR(150)    NOT NULL,
  explanation       TEXT            NOT NULL COMMENT '이 단계 설명',
  code              MEDIUMTEXT      NOT NULL COMMENT '이 단계에서 보여줄 코드',
  highlight_start   INT UNSIGNED    NULL     COMMENT '주요 알고리즘 표시 시작 줄',
  highlight_end     INT UNSIGNED    NULL     COMMENT '주요 알고리즘 표시 끝 줄',
  PRIMARY KEY (step_id),
  UNIQUE KEY uk_steps_project_no (project_id, step_no),
  CONSTRAINT fk_steps_project FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='프로젝트 단계별 코드';

CREATE TABLE project_concepts (
  project_id        BIGINT UNSIGNED NOT NULL,
  concept_id        INT UNSIGNED    NOT NULL,
  is_weak_target    BOOLEAN         NOT NULL DEFAULT FALSE COMMENT '틀린 개념을 반영하려고 넣은 개념인지',
  PRIMARY KEY (project_id, concept_id),
  KEY idx_pc_concept (concept_id) COMMENT '틀린 개념이 쓰인 POOL 프로젝트 찾기',
  CONSTRAINT fk_pc_project FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
  CONSTRAINT fk_pc_concept FOREIGN KEY (concept_id) REFERENCES concepts(concept_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='프로젝트에 쓰인 개념 (프로젝트 ↔ 개념 연결)';

CREATE TABLE problems (
  problem_id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  project_id        BIGINT UNSIGNED NOT NULL,
  step_id           BIGINT UNSIGNED NULL     COMMENT '어느 단계의 문제인지. 고급 PROJECT_WRITE만 프로젝트 전체라 NULL(그 외는 FastAPI에서 필수 확인)',
  concept_id        INT UNSIGNED    NULL     COMMENT '이 문제가 묻는 개념(틀리면 틀린 개념으로 저장)',
  problem_type      ENUM('FILL_BLANK','FUNCTION_WRITE','PROJECT_WRITE','MULTIPLE_CHOICE') NOT NULL
                    COMMENT '코드 빈칸 / 주요 함수 작성 / 주제+요구사항 프로젝트 작성 / 객관식 확인 퀴즈',
  question          TEXT            NOT NULL COMMENT '문제 지문',
  code_template     MEDIUMTEXT      NULL     COMMENT '학습자에게 보여줄 코드: 빈칸이 뚫린 코드(____) 또는 함수 틀',
  function_signature VARCHAR(300)   NULL     COMMENT '작성할 함수 시그니처 예: def bfs(graph, start, goal) -> list (초급·중급 필수)',
  blank_line        SMALLINT UNSIGNED NULL   COMMENT '초급 빈칸 줄 번호(1부터). AI 서버가 blank_text를 줄 번호로 바꿔 준 값',
  requirements      JSON            NULL     COMMENT '고급: 요구사항 목록 예: ["노선 추가","최단 경로 출력"]',
  intent            VARCHAR(300)    NULL     COMMENT '출제 의도(써야 하는 방법). 의도 우회 판정에 사용',
  choices           JSON            NULL     COMMENT '객관식 보기',
  model_answer      MEDIUMTEXT      NOT NULL COMMENT '모범 답안',
  tests             JSON            NULL     COMMENT 'assert 테스트 목록 ["assert f(1)==2", ...]. 저장 전 모범 답안으로 실행해 모두 통과한 것만 저장(초급·중급 필수)',
  rubric            JSON            NULL     COMMENT 'rubric 단계 결과(채점 기준): [{"item":"...","points":40}, ...]',
  default_hint      VARCHAR(500)    NULL     COMMENT '기본 힌트: AI 힌트가 3초 안에 안 오면 대신 보여줌',
  max_score         TINYINT UNSIGNED NOT NULL DEFAULT 100,
  PRIMARY KEY (problem_id),
  KEY idx_problems_project (project_id),
  CONSTRAINT fk_problems_project FOREIGN KEY (project_id) REFERENCES projects(project_id)   ON DELETE CASCADE,
  CONSTRAINT fk_problems_step    FOREIGN KEY (step_id)    REFERENCES project_steps(step_id) ON DELETE CASCADE,
  CONSTRAINT fk_problems_concept FOREIGN KEY (concept_id) REFERENCES concepts(concept_id)   ON DELETE SET NULL,
  CONSTRAINT ck_problems_json CHECK ((choices IS NULL OR JSON_VALID(choices)) AND (rubric IS NULL OR JSON_VALID(rubric))
                                     AND (requirements IS NULL OR JSON_VALID(requirements)) AND (tests IS NULL OR JSON_VALID(tests))),
  CONSTRAINT ck_problems_type CHECK (problem_type <> 'PROJECT_WRITE' OR requirements IS NOT NULL),
  CONSTRAINT ck_problems_blank CHECK (problem_type <> 'FILL_BLANK' OR (blank_line IS NOT NULL AND tests IS NOT NULL)),
  CONSTRAINT ck_problems_func  CHECK (problem_type <> 'FUNCTION_WRITE' OR (function_signature IS NOT NULL AND tests IS NOT NULL))
) ENGINE=InnoDB COMMENT='프로젝트 안 문제 + 채점 기준 + 기본 힌트';

CREATE TABLE problem_attempts (
  attempt_id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  problem_id        BIGINT UNSIGNED NOT NULL,
  user_id           BIGINT UNSIGNED NOT NULL,
  submitted_answer  MEDIUMTEXT      NOT NULL COMMENT '학습자가 작성한 코드/답',
  answer_hash       CHAR(64)        NOT NULL COMMENT '공백 정리한 답안의 SHA-256. 같은 답이면 저장된 채점 결과 재사용',
  status            ENUM('GRADING','GRADED','FAILED') NOT NULL DEFAULT 'GRADING' COMMENT 'AI 채점 진행 상태',
  score             TINYINT UNSIGNED NULL COMMENT '0~100',
  verdict           ENUM('CORRECT','WRONG','OFF_INTENT') NULL COMMENT '정답 / 오류 / 의도와 다름(동작하지만 출제 의도를 피함)',
  test_result       JSON            NULL COMMENT 'grade 전에 웹 컨테이너가 학습자 코드로 assert 테스트를 돌린 결과 {"passed":2,"total":3,"failed":["..."],"error":null}',
  grading_detail    JSON            NULL COMMENT 'grade 단계 결과: 항목별 결과·감점 이유·버그 줄',
  feedback          TEXT            NULL COMMENT '학습자에게 보여줄 피드백',
  hints_used        TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '이 풀이에서 받은 힌트 수',
  submitted_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  graded_at         DATETIME        NULL,
  PRIMARY KEY (attempt_id),
  KEY idx_pa_user_date (user_id, submitted_at),
  KEY idx_pa_reuse (problem_id, answer_hash, status) COMMENT '같은 문제·같은 답 채점 결과 찾기',
  CONSTRAINT fk_pa_problem FOREIGN KEY (problem_id) REFERENCES problems(problem_id) ON DELETE CASCADE,
  CONSTRAINT fk_pa_user    FOREIGN KEY (user_id)    REFERENCES users(user_id)       ON DELETE CASCADE,
  CONSTRAINT ck_pa_score   CHECK (score IS NULL OR score <= 100),
  CONSTRAINT ck_pa_json    CHECK ((grading_detail IS NULL OR JSON_VALID(grading_detail)) AND (test_result IS NULL OR JSON_VALID(test_result)))
) ENGINE=InnoDB COMMENT='문제 풀이·채점 기록 (다시 풀면 행이 하나 더 생김)';

CREATE TABLE problem_hints (
  hint_id           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  problem_id        BIGINT UNSIGNED NOT NULL,
  user_id           BIGINT UNSIGNED NOT NULL,
  hint_no           TINYINT UNSIGNED NOT NULL COMMENT '이 문제에서 몇 번째 힌트인지(1부터)',
  answer_snapshot   MEDIUMTEXT      NULL     COMMENT '힌트를 요청할 때까지 학습자가 쓴 코드',
  hint_text         VARCHAR(1000)   NOT NULL COMMENT '보여준 힌트',
  source            ENUM('AI','DEFAULT') NOT NULL COMMENT 'AI 힌트 / 3초 초과·오류로 기본 힌트 대체',
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (hint_id),
  UNIQUE KEY uk_hint_no (user_id, problem_id, hint_no),
  CONSTRAINT fk_hint_problem FOREIGN KEY (problem_id) REFERENCES problems(problem_id) ON DELETE CASCADE,
  CONSTRAINT fk_hint_user    FOREIGN KEY (user_id)    REFERENCES users(user_id)       ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='학습자가 받은 힌트 기록 (다시 들어와도 받은 힌트를 그대로 보여줌)';

CREATE TABLE concept_quiz_questions (
  question_id       INT UNSIGNED    NOT NULL AUTO_INCREMENT,
  concept_id        INT UNSIGNED    NOT NULL COMMENT '묻는 개념',
  question_text     VARCHAR(500)    NOT NULL COMMENT '예: 원형 큐가 무엇인가요?',
  level             ENUM('BEGINNER','INTERMEDIATE','ADVANCED') NOT NULL,
  model_answer      TEXT            NOT NULL COMMENT '모범 답안',
  rubric            JSON            NOT NULL COMMENT '채점 기준표: [{"item":"FIFO 구조 설명","points":30}, ...]',
  is_active         BOOLEAN         NOT NULL DEFAULT TRUE,
  created_by        BIGINT UNSIGNED NULL COMMENT '등록한 관리자',
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (question_id),
  KEY idx_cqq_concept (concept_id),
  CONSTRAINT fk_cqq_concept FOREIGN KEY (concept_id) REFERENCES concepts(concept_id) ON DELETE CASCADE,
  CONSTRAINT fk_cqq_admin   FOREIGN KEY (created_by) REFERENCES users(user_id)       ON DELETE SET NULL,
  CONSTRAINT ck_cqq_rubric  CHECK (JSON_VALID(rubric))
) ENGINE=InnoDB COMMENT='개념 퀴즈 질문과 채점 기준표(관리자 관리)';

CREATE TABLE concept_quiz_attempts (
  attempt_id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  question_id       INT UNSIGNED    NOT NULL,
  user_id           BIGINT UNSIGNED NOT NULL,
  answer_text       TEXT            NOT NULL COMMENT '학습자가 줄글로 쓴 설명',
  status            ENUM('GRADING','GRADED','FAILED') NOT NULL DEFAULT 'GRADING',
  score             TINYINT UNSIGNED NULL COMMENT '100점 만점',
  deductions        JSON            NULL COMMENT '감점 항목·위치·이유',
  feedback          TEXT            NULL COMMENT '보완점',
  human_score       TINYINT UNSIGNED NULL COMMENT '벤치마크용 사람 채점 점수(선택)',
  submitted_at      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  graded_at         DATETIME        NULL,
  PRIMARY KEY (attempt_id),
  KEY idx_cqa_user_date (user_id, submitted_at),
  CONSTRAINT fk_cqa_question FOREIGN KEY (question_id) REFERENCES concept_quiz_questions(question_id) ON DELETE CASCADE,
  CONSTRAINT fk_cqa_user     FOREIGN KEY (user_id)     REFERENCES users(user_id) ON DELETE CASCADE,
  CONSTRAINT ck_cqa_score    CHECK ((score IS NULL OR score <= 100) AND (human_score IS NULL OR human_score <= 100)),
  CONSTRAINT ck_cqa_json     CHECK (deductions IS NULL OR JSON_VALID(deductions))
) ENGINE=InnoDB COMMENT='개념 퀴즈 답안·AI 채점 기록';

CREATE TABLE daily_study (
  user_id           BIGINT UNSIGNED NOT NULL,
  study_date        DATE            NOT NULL,
  problems_solved   SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '푼 프로젝트 문제 수',
  problems_correct  SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '맞힌 프로젝트 문제 수',
  quizzes_taken     SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '개념 퀴즈 응시 수',
  quiz_score_sum    INT UNSIGNED    NOT NULL DEFAULT 0 COMMENT '개념 퀴즈 점수 합(평균 계산용)',
  vocab_reviewed    SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '단어장 복습 카드 수',
  PRIMARY KEY (user_id, study_date),
  CONSTRAINT fk_ds_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='날짜별 학습 기록 (마이페이지 그래프·연속 학습일)';

CREATE TABLE ai_logs (
  log_id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id           BIGINT UNSIGNED NULL,
  project_id        BIGINT UNSIGNED NULL,
  prompt_type       ENUM('PROBLEM_GEN','RUBRIC_GEN','PROBLEM_GRADE','QUIZ_GRADE','CONCEPT_GEN','LEVEL_SUGGEST','HINT') NOT NULL
                    COMMENT '문제 생성(generate·topic) / 채점 기준(rubric) / 문제 채점(grade) / 개념 퀴즈 채점 / 개념 생성 / 난이도 제안 / 힌트',
  request_payload   JSON            NULL COMMENT 'AI에 보낸 입력',
  response_text     LONGTEXT        NULL COMMENT 'AI 원본 응답',
  is_valid          BOOLEAN         NOT NULL DEFAULT FALSE COMMENT 'JSON 형식 검증 통과 여부',
  error_message     VARCHAR(500)    NULL,
  retry_count       TINYINT UNSIGNED NOT NULL DEFAULT 0,
  latency_ms        INT UNSIGNED    NULL COMMENT '응답 시간(ms)',
  created_at        DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (log_id),
  KEY idx_ai_type_date (prompt_type, created_at),
  KEY idx_ai_valid (is_valid, created_at),
  CONSTRAINT fk_ai_user    FOREIGN KEY (user_id)    REFERENCES users(user_id)       ON DELETE SET NULL,
  CONSTRAINT fk_ai_project FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE SET NULL,
  CONSTRAINT ck_ai_json    CHECK (request_payload IS NULL OR JSON_VALID(request_payload))
) ENGINE=InnoDB COMMENT='AI 호출 기록 (관리자 오류 확인·응답 시간 측정)';

START TRANSACTION;
INSERT INTO codegang_test.users (user_id, email, password_hash, nickname, role, level, level_test_taken, has_interest, interest_text,
                   current_streak, longest_streak, last_study_date, status) VALUES
 (1, 'admin@example.invalid',  NULL, '테스트관리자', 'ADMIN',   NULL,           FALSE, FALSE, NULL,            0, 0, NULL, 'ACTIVE'),
 (2, 'new@example.invalid',    NULL, '초급자_관심사없음', 'LEARNER', 'BEGINNER', FALSE, FALSE, NULL,         0, 0, NULL, 'ACTIVE'),
 (3, 'begin@example.invalid',  NULL, '초급자_연속중', 'LEARNER', 'BEGINNER',     TRUE,  TRUE,  '게임',          3, 3, CURDATE() - INTERVAL 1 DAY, 'ACTIVE'),
 (4, 'mid@example.invalid',    NULL, '중급자_연속끊김', 'LEARNER', 'INTERMEDIATE', TRUE, TRUE, '지하철 길찾기', 5, 7, CURDATE() - INTERVAL 3 DAY, 'ACTIVE'),
 (5, 'social@example.invalid', NULL,  '고급자_소셜전용', 'LEARNER', 'ADVANCED', TRUE,  TRUE,  '주식 차트',     1, 1, CURDATE(), 'ACTIVE'),
 (6, 'bye@example.invalid',    NULL, '탈퇴회원', 'LEARNER', 'BEGINNER',     TRUE,  FALSE, NULL,            0, 2, CURDATE() - INTERVAL 30 DAY, 'WITHDRAWN');

INSERT INTO codegang_test.social_accounts (user_id, provider, provider_user_id) VALUES
 (5, 'GOOGLE', 'google-test-0001'),
 (5, 'NAVER',  'naver-test-0001');

INSERT INTO codegang_test.level_test_questions (question_text, choices, answer_index, target_level, sort_order, created_by, is_active) VALUES
 ('리스트 a=[1,2,3]에서 a[-1]의 값은?', '["1","2","3","오류"]', 2, 'BEGINNER', 1, 1, TRUE),
 ('먼저 넣은 데이터를 먼저 꺼내는 자료구조는?', '["스택","큐","트리","해시"]', 1, 'INTERMEDIATE', 2, 1, TRUE),
 ('정렬된 n개에서 이진 탐색의 시간 복잡도는?', '["O(1)","O(log n)","O(n)","O(n log n)"]', 1, 'ADVANCED', 3, 1, TRUE),
 ('(비활성) 예전 문항', '["A","B"]', 0, 'BEGINNER', 9, 1, FALSE);

INSERT INTO codegang_test.level_change_logs (user_id, from_level, to_level, source, test_score, changed_at) VALUES
 (2, NULL, 'BEGINNER', 'SELF', NULL, NOW() - INTERVAL 10 DAY),
 (3, NULL, 'BEGINNER', 'TEST', 1, NOW() - INTERVAL 10 DAY),
 (4, NULL, 'BEGINNER', 'TEST', 1, NOW() - INTERVAL 20 DAY),
 (4, 'BEGINNER', 'INTERMEDIATE', 'AI_SUGGESTION', NULL, NOW() - INTERVAL 5 DAY),
 (5, NULL, 'ADVANCED', 'TEST', 3, NOW() - INTERVAL 2 DAY);

INSERT INTO codegang_test.level_suggestions (user_id, current_level, suggested_level, reason, status, created_at, responded_at) VALUES
 (4, 'BEGINNER', 'INTERMEDIATE', '최근 10문제 정답률 90%', 'ACCEPTED', NOW() - INTERVAL 5 DAY, NOW() - INTERVAL 5 DAY),
 (3, 'BEGINNER', 'INTERMEDIATE', '최근 10문제 정답률 85%', 'PENDING', NOW(), NULL);

INSERT INTO codegang_test.concepts (concept_id, name, category, summary, description, source, is_verified, created_by) VALUES
 (1, '리스트', 'PYTHON', '여러 값을 순서대로 담는 파이썬 자료형', '대괄호 []로 만들고 인덱스로 꺼낸다.', 'BASIC', TRUE, 1),
 (2, '스택', 'DATA_STRUCTURE', '나중에 넣은 것을 먼저 꺼내는 구조(LIFO)', 'push로 넣고 pop으로 꺼낸다.', 'BASIC', TRUE, 1),
 (3, '큐', 'DATA_STRUCTURE', '먼저 넣은 것을 먼저 꺼내는 구조(FIFO)', '뒤로 넣고 앞에서 꺼낸다.', 'BASIC', TRUE, 1),
 (4, '원형 큐', 'DATA_STRUCTURE', '배열 끝과 처음을 이어 공간을 재사용하는 큐', '(i+1) % 크기로 인덱스를 움직인다.', 'BASIC', TRUE, 1),
 (5, 'BFS', 'ALGORITHM', '가까운 곳부터 넓게 탐색', '큐를 사용해 거리 순으로 방문한다.', 'BASIC', TRUE, 1),
 (6, '이진 탐색', 'ALGORITHM', '정렬된 데이터를 반씩 줄여 찾기', 'O(log n).', 'BASIC', TRUE, 1),
 (7, '다익스트라', 'ALGORITHM', '가중치 그래프의 최단 경로', '우선순위 큐로 가장 가까운 정점부터 확정한다.', 'AI', FALSE, 4);

INSERT INTO codegang_test.user_vocab (user_id, concept_id, status, added_from, review_count) VALUES
 (3, 2, 'REVIEW', 'MANUAL', 1),
 (3, 3, 'REVIEW', 'PROJECT', 0),
 (4, 5, 'MEMORIZED', 'PROJECT', 4),
 (4, 7, 'REVIEW', 'PROJECT', 0);

INSERT INTO codegang_test.user_weak_concepts (user_id, concept_id, wrong_count, is_resolved) VALUES
 (3, 4, 1, FALSE),
 (4, 4, 3, FALSE),
 (4, 7, 1, FALSE),
 (4, 5, 2, TRUE);

INSERT INTO codegang_test.projects (project_id, source, created_for, title, topic, is_random_topic, level, overview, full_code, prompt_input, status, ready_at) VALUES
 (1, 'POOL', NULL, '지하철 최단 경로 찾기', '지하철 길찾기', FALSE, 'INTERMEDIATE', '역을 정점, 노선을 간선으로 보고 최단 경로를 찾는다.',
  'from collections import deque\n# ... 전체 코드 ...', NULL, 'READY', NOW() - INTERVAL 30 DAY),
 (2, 'POOL', NULL, '게임 점수판 만들기', '게임', FALSE, 'BEGINNER', '플레이어 점수를 리스트에 저장하고 순위를 보여 준다.',
  'scores = []\n# ... 전체 코드 ...', NULL, 'READY', NOW() - INTERVAL 30 DAY),
 (3, 'AI', 3, NULL, '게임', FALSE, 'BEGINNER', NULL, NULL, '{"level":"BEGINNER","interest":"게임","weak":["원형 큐"]}', 'GENERATING', NULL),
 (4, 'AI', 2, NULL, '날씨 알림 봇', TRUE, 'BEGINNER', NULL, NULL, '{"level":"BEGINNER","interest":null,"weak":[]}', 'FAILED', NULL),
 (5, 'POOL', NULL, '주식 이동평균 알림기', '주식 차트', FALSE, 'ADVANCED', '종가 목록으로 이동평균을 구하고 골든크로스를 알린다.',
  '# 모범 답안 전체 코드 ...', NULL, 'READY', NOW() - INTERVAL 30 DAY),
 (6, 'AI', 4, '지하철 환승 최소 경로', '지하철 길찾기', FALSE, 'INTERMEDIATE', '환승 횟수를 가중치로 두고 최소 환승 경로를 찾는다.',
  'import heapq\n# ... 전체 코드 ...', '{"level":"INTERMEDIATE","interest":"지하철 길찾기","weak":["원형 큐","다익스트라"]}', 'READY', NOW() - INTERVAL 1 DAY);

INSERT INTO codegang_test.user_projects (user_id, project_id, status, current_step, started_at, completed_at) VALUES
 (4, 1, 'IN_PROGRESS', 2, NOW() - INTERVAL 4 DAY, NULL),
 (3, 2, 'COMPLETED',   1, NOW() - INTERVAL 2 DAY, NOW() - INTERVAL 2 DAY),
 (2, 2, 'IN_PROGRESS', 1, NOW() - INTERVAL 1 HOUR, NULL),
 (5, 5, 'IN_PROGRESS', 1, NOW(), NULL);

INSERT INTO codegang_test.project_steps (step_id, project_id, step_no, title, explanation, code, highlight_start, highlight_end) VALUES
 (1, 1, 1, '노선도를 그래프로 만들기', '역 이름을 키로, 연결된 역 목록을 값으로 저장한다.', 'graph = {"서울역": ["시청", "회현"]}', 1, 1),
 (2, 1, 2, 'BFS로 최단 경로 찾기', '큐에서 역을 하나씩 꺼내 이웃 역을 방문한다.', 'def bfs(graph, start, goal):\n    ...', 1, 2),
 (3, 2, 1, '최고 점수 찾기', '점수 리스트에서 가장 큰 값을 찾는다.', 'best = scores[0]\nfor s in scores:\n    if s > best:\n        best = ____', 3, 4),
 (4, 6, 1, '환승 가중치 그래프', '같은 노선은 0, 환승은 1로 둔다.', 'heapq.heappush(pq, (0, start))', 1, 1);

INSERT INTO codegang_test.project_concepts (project_id, concept_id, is_weak_target) VALUES
 (1, 5, FALSE), (1, 3, FALSE), (2, 1, FALSE), (6, 7, TRUE), (6, 4, TRUE);

INSERT INTO codegang_test.problems (problem_id, project_id, step_id, concept_id, problem_type, question, code_template, function_signature, blank_line, requirements, intent, choices, model_answer, tests, rubric, default_hint) VALUES
 (1, 1, 2, 5, 'FUNCTION_WRITE', 'bfs(graph, start, goal) 함수를 작성해 최단 경로(역 목록)를 반환하세요.', 'def bfs(graph, start, goal):\n    # 여기에 작성', 'def bfs(graph: dict, start: str, goal: str) -> list', NULL, NULL,
  'collections.deque로 BFS를 구현한다(재귀 DFS 금지)', NULL, 'q = deque([[start]]) ...',
  '["assert bfs({\\"A\\":[\\"B\\"],\\"B\\":[\\"C\\"],\\"C\\":[]}, \\"A\\", \\"C\\") == [\\"A\\",\\"B\\",\\"C\\"]","assert bfs({\\"A\\":[]}, \\"A\\", \\"A\\") == [\\"A\\"]"]',
  '[{"item":"deque로 큐 사용","points":40},{"item":"방문 처리","points":30},{"item":"경로 반환","points":30}]', '가까운 역부터 차례로 꺼내려면 어떤 자료구조가 필요할까요?'),
 (2, 1, 2, 3, 'MULTIPLE_CHOICE', 'BFS에 쓰는 자료구조는?', NULL, NULL, NULL, NULL, NULL, '["스택","큐","힙","트리"]', '큐', NULL,
  '[{"item":"정답 선택","points":100}]', NULL),
 (3, 2, 3, 1, 'FILL_BLANK', '빈칸을 채워 최고 점수를 구하세요.', 'def best_score(scores):\n    best = scores[0]\n    for s in scores:\n        if s > best:\n            best = ____\n    return best', 'def best_score(scores: list) -> int', 5, NULL, '반복문 안에서 비교해 갱신한다(max() 사용 금지)', NULL, 's',
  '["assert best_score([3, 9, 4]) == 9","assert best_score([5]) == 5"]',
  '[{"item":"현재 값 s로 갱신","points":100}]', '지금 보고 있는 점수를 담은 변수는 무엇일까요?'),
 (4, 5, NULL, 6, 'PROJECT_WRITE', '주어진 요구사항을 만족하는 이동평균 알림 프로그램을 작성하세요.', NULL, NULL, NULL,
  '["종가 리스트 입력","5일·20일 이동평균 계산","골든크로스 날짜 출력"]', '슬라이딩 윈도우로 합을 갱신한다(매번 sum() 금지)', NULL, '# 모범 답안 ...', NULL,
  '[{"item":"요구사항 3개 충족","points":60},{"item":"슬라이딩 윈도우","points":30},{"item":"코드 구조","points":10}]', '매일 합계를 처음부터 다시 더할 필요가 있을까요?');

INSERT INTO codegang_test.problem_attempts (problem_id, user_id, submitted_answer, answer_hash, status, score, verdict, test_result, grading_detail, feedback, hints_used, submitted_at, graded_at) VALUES
 (1, 4, 'def bfs(g,s,t):\n    return dfs(g,s,t)', SHA2('def bfs(g,s,t):\n    return dfs(g,s,t)',256), 'GRADED', 50, 'OFF_INTENT', '{"passed":2,"total":2,"failed":[],"error":null}',
  '[{"item":"deque로 큐 사용","got":0},{"item":"방문 처리","got":20},{"item":"경로 반환","got":30}]', '경로는 나오지만 BFS가 아니라 재귀 DFS예요.', 2, NOW() - INTERVAL 3 DAY, NOW() - INTERVAL 3 DAY),
 (1, 4, 'q = deque([[start]]) ...', SHA2('q = deque([[start]]) ...',256), 'GRADED', 95, 'CORRECT', '{"passed":2,"total":2,"failed":[],"error":null}',
  '[{"item":"deque로 큐 사용","got":40},{"item":"방문 처리","got":25},{"item":"경로 반환","got":30}]', '정답! 방문 표시를 넣을 때 위치만 다듬어 봐요.', 2, NOW() - INTERVAL 3 DAY, NOW() - INTERVAL 3 DAY),
 (2, 4, '큐', SHA2('큐',256), 'GRADING', NULL, NULL, NULL, NULL, NULL, 0, NOW(), NULL),
 (3, 3, 's', SHA2('s',256), 'GRADED', 100, 'CORRECT', '{"passed":2,"total":2,"failed":[],"error":null}', '[{"item":"현재 값 s로 갱신","got":100}]', '정답이에요!', 0, NOW() - INTERVAL 2 DAY, NOW() - INTERVAL 2 DAY),
 (3, 2, 'best', SHA2('best',256), 'GRADED', 0, 'WRONG', '{"passed":1,"total":2,"failed":["assert best_score([3, 9, 4]) == 9"],"error":null}', '[{"item":"현재 값 s로 갱신","got":0}]', 'best에 자기 자신을 넣으면 값이 안 바뀌어요.', 1, NOW() - INTERVAL 30 MINUTE, NOW() - INTERVAL 30 MINUTE),
 (3, 2, 's', SHA2('s',256), 'GRADED', 100, 'CORRECT', '{"passed":2,"total":2,"failed":[],"error":null}', '[{"item":"현재 값 s로 갱신","got":100}]', '정답이에요!', 1, NOW() - INTERVAL 10 MINUTE, NOW() - INTERVAL 10 MINUTE);

INSERT INTO codegang_test.problem_hints (problem_id, user_id, hint_no, answer_snapshot, hint_text, source, created_at) VALUES
 (1, 4, 1, 'def bfs(g,s,t):\n    pass', '시작 역과 가까운 역부터 차례로 꺼내 보세요. 재귀 대신 반복문을 써요.', 'AI', NOW() - INTERVAL 3 DAY),
 (1, 4, 2, 'def bfs(g,s,t):\n    return dfs(g,s,t)', '가까운 역부터 차례로 꺼내려면 어떤 자료구조가 필요할까요?', 'DEFAULT', NOW() - INTERVAL 3 DAY),
 (3, 2, 1, 'best = best', '반복문에서 지금 보고 있는 점수는 s에 들어 있어요.', 'AI', NOW() - INTERVAL 20 MINUTE);

INSERT INTO codegang_test.concept_quiz_questions (question_id, concept_id, question_text, level, model_answer, rubric, created_by) VALUES
 (1, 4, '원형 큐가 무엇인가요?', 'INTERMEDIATE', '배열의 끝과 처음을 연결해 빈 공간을 재사용하는 큐다.',
  '[{"item":"FIFO 구조","points":30},{"item":"끝과 처음 연결","points":40},{"item":"공간 재사용 이유","points":30}]', 1),
 (2, 2, '스택을 설명해 보세요.', 'BEGINNER', '나중에 넣은 것을 먼저 꺼내는 LIFO 구조다.',
  '[{"item":"LIFO","points":60},{"item":"push/pop","points":40}]', 1);

INSERT INTO codegang_test.concept_quiz_attempts (question_id, user_id, answer_text, status, score, deductions, feedback, human_score, submitted_at, graded_at) VALUES
 (1, 4, '큐인데 동그랗게 이어져 있어요.', 'GRADED', 55, '[{"item":"공간 재사용 이유","lost":30,"where":"전체"}]', '왜 이어 붙이는지 설명을 추가해 보세요.', 60, NOW() - INTERVAL 4 DAY, NOW() - INTERVAL 4 DAY),
 (2, 3, '나중에 넣은 걸 먼저 빼는 구조이고 push, pop을 써요.', 'GRADED', 100, '[]', '완벽해요!', 100, NOW() - INTERVAL 1 DAY, NOW() - INTERVAL 1 DAY);

INSERT INTO codegang_test.daily_study (user_id, study_date, problems_solved, problems_correct, quizzes_taken, quiz_score_sum, vocab_reviewed) VALUES
 (4, CURDATE() - INTERVAL 7 DAY, 3, 2, 0, 0, 2),
 (4, CURDATE() - INTERVAL 6 DAY, 2, 2, 1, 80, 0),
 (4, CURDATE() - INTERVAL 5 DAY, 4, 3, 0, 0, 1),
 (4, CURDATE() - INTERVAL 4 DAY, 1, 0, 1, 55, 3),
 (4, CURDATE() - INTERVAL 3 DAY, 2, 1, 0, 0, 0),
 (3, CURDATE() - INTERVAL 3 DAY, 1, 1, 0, 0, 0),
 (3, CURDATE() - INTERVAL 2 DAY, 2, 1, 0, 0, 1),
 (3, CURDATE() - INTERVAL 1 DAY, 0, 0, 1, 100, 2),
 (5, CURDATE(), 1, 1, 0, 0, 0);

INSERT INTO codegang_test.ai_logs (user_id, project_id, prompt_type, request_payload, response_text, is_valid, error_message, retry_count, latency_ms) VALUES
 (4, 6, 'PROBLEM_GEN', '{"level":"INTERMEDIATE"}', '{"title":"지하철 환승 최소 경로"}', TRUE, NULL, 0, 31800),
 (4, 6, 'RUBRIC_GEN',  '{"project_id":6}', '[{"item":"우선순위 큐 사용","points":40}]', TRUE, NULL, 0, 9100),
 (2, 4, 'PROBLEM_GEN', '{"level":"BEGINNER"}', '죄송합니다, 코드를 생성할 수 없습니다', FALSE, 'JSON 파싱 실패', 2, 15300),
 (4, 1, 'HINT', '{"problem_id":1,"hint_no":2}', NULL, FALSE, '3초 초과 → 기본 힌트 제공', 0, 3000),
 (4, NULL, 'QUIZ_GRADE', '{"question_id":1}', '{"score":55}', TRUE, NULL, 1, 4300);

COMMIT;
