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
