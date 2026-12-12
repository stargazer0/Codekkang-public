-- 코드깡 | 운영 저장 경로 조회 · MariaDB 11.4
-- codekkang은 로그인·일반 학습·이관 대응표, codegang은 v1.2 설계 DB다.
-- 두 스키마에서 대상 테이블에 SELECT 권한을 가진 진단용 연결을 사용한다.
-- 새 연결을 열어 아래 변수만 설정하고 같은 연결에서 이 파일을 실행한다.
--   SET @legacy_user_id = 42;       -- 예시 번호. 실제 확인할 codekkang.users.id로 교체
--   SET @project_slug = NULL, @project_version = NULL;
--   SET @studio_uuid = NULL, @assignment_uuid = NULL;
--   SOURCE 03-operational-queries.sql
-- 선택 변수가 NULL이면 해당 사용자의 범위에서 필터를 생략한다. 사용자 번호가
-- 없으면 O1~O4는 행을 반환하지 않는다. O5는 전체 서비스의 집계다.
-- 로그인 자격, 학생이 쓴 코드와 피드백 본문은 출력하지 않는다.

SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY;

-- O1  일반 프로젝트의 고정 버전 · 점수 · 이어 풀 단계
-- 한 행은 사용자에게 배정됐거나 이전에 시작한 프로젝트의 한 버전이다.
-- 문서형 프로젝트는 발행 시 고정한 JSON의 단계 순서와 완료 수로 계산한다.
-- 초기 단일 문제형 프로젝트는 앱이 여는 첫 단계의 저장 점수를 사용한다.
WITH pins AS (
    SELECT project_slug, version FROM codekkang.assignments WHERE user_id = @legacy_user_id
    UNION
    SELECT project_slug, version FROM codekkang.learner_projects WHERE user_id = @legacy_user_id
), pinned AS (
    SELECT v.slug, v.version, v.title, d.document
    FROM pins
    JOIN codekkang.project_versions v ON v.slug = pins.project_slug AND v.version = pins.version
    LEFT JOIN codekkang.course_projects d ON d.slug = v.slug AND d.version = v.version
    WHERE (@project_slug IS NULL OR v.slug = @project_slug)
      AND (@project_version IS NULL OR v.version = @project_version)
), legacy_candidates AS (
    SELECT p.slug, p.version, s.step_id, ROW_NUMBER() OVER (
               PARTITION BY p.slug, p.version ORDER BY s.step_id, q.question_id) AS position_no
    FROM pinned p
    JOIN codekkang.steps s ON s.project_slug = p.slug AND s.version = p.version
    JOIN codekkang.questions q ON q.project_slug = s.project_slug AND q.version = s.version
                              AND q.step_id = s.step_id
    WHERE p.document IS NULL
), displayed_steps AS (
    SELECT p.slug, p.version, j.position_no, j.step_id, 1 AS has_document
    FROM pinned p
    CROSS JOIN JSON_TABLE(COALESCE(p.document, '{"steps":[]}'), '$.steps[*]' COLUMNS(
        position_no FOR ORDINALITY, step_id VARCHAR(64) PATH '$.id')) AS j
    UNION ALL
    SELECT slug, version, position_no, step_id, 0 FROM legacy_candidates WHERE position_no = 1
), metrics AS (
    SELECT s.slug, s.version, COUNT(*) AS total_steps,
           SUM(COALESCE(g.score, 0) = 100) AS completed_steps,
           CASE WHEN MAX(s.has_document) = 1
                THEN FLOOR(100 * SUM(COALESCE(g.score, 0) = 100) / COUNT(*))
                ELSE MAX(COALESCE(g.score, 0)) END AS displayed_score,
           COALESCE(MIN(CASE WHEN COALESCE(g.score, 0) < 100 THEN s.position_no END),
                    MAX(s.position_no)) AS reopen_step
    FROM displayed_steps s
    LEFT JOIN codekkang.step_progress g ON g.user_id = @legacy_user_id AND g.project_slug = s.slug
                                       AND g.version = s.version AND BINARY g.step_id = BINARY s.step_id
    GROUP BY s.slug, s.version
)
SELECT p.slug, p.version, p.title, (a.user_id IS NOT NULL) AS current_assignment,
       m.displayed_score, m.completed_steps, m.total_steps, m.reopen_step
FROM pinned p JOIN metrics m ON m.slug = p.slug AND m.version = p.version
LEFT JOIN codekkang.assignments a ON a.user_id = @legacy_user_id
                                 AND a.project_slug = p.slug AND a.version = p.version
ORDER BY current_assignment DESC, p.slug, p.version;

-- O2  ‘AI 프로젝트 만들기’ 보관함
-- 사용자 화면과 같이 최신 생성 묶음의 후보 및 언제든 저장·시작한 프로젝트를
-- 프로젝트당 한 행으로 표시한다. 시작 전에는 current_step이 NULL이다.
WITH shelf AS (
    SELECT b.studio_id, p.project_id, p.created_for, p.title,
           JSON_UNQUOTE(JSON_EXTRACT(p.prompt_input, '$.studio.createdAt')) AS created_stamp,
           CAST(JSON_UNQUOTE(JSON_EXTRACT(p.prompt_input, '$.studio.position')) AS UNSIGNED) AS position_no,
           JSON_UNQUOTE(JSON_EXTRACT(p.prompt_input, '$.studio.requestId')) AS batch_id,
           JSON_EXTRACT(p.prompt_input, '$.studio.saved') = 1 AS saved
    FROM codekkang.cw_design_users u
    JOIN codegang.projects p ON p.created_for = u.user_id
    JOIN codekkang.studio_design_projects b ON b.project_id = p.project_id
    WHERE u.legacy_user_id = @legacy_user_id
), latest_batch AS (
    SELECT batch_id FROM shelf ORDER BY created_stamp DESC, studio_id DESC LIMIT 1
)
SELECT s.studio_id, s.project_id, s.title,
       CASE WHEN e.status = 'COMPLETED' THEN 'completed'
            WHEN e.status = 'IN_PROGRESS' THEN 'active'
            WHEN e.user_project_id IS NOT NULL THEN e.status
            WHEN s.saved THEN 'saved' ELSE 'candidate' END AS shelf_status,
       e.current_step,
       (SELECT COUNT(*) FROM codegang.project_steps t WHERE t.project_id = s.project_id) AS total_steps
FROM shelf s LEFT JOIN codegang.user_projects e
    ON e.user_id = s.created_for AND e.project_id = s.project_id
WHERE (e.user_project_id IS NOT NULL OR s.saved OR s.batch_id = (SELECT batch_id FROM latest_batch))
  AND (@studio_uuid IS NULL OR s.studio_id = @studio_uuid)
ORDER BY s.created_stamp DESC, s.position_no, s.studio_id;

-- O3  시작한 AI 프로젝트의 단계별 마지막 제출 · 재접속 위치
-- 한 행은 한 단계다. 마지막 제출이 오답이면 코드·피드백의 보존 여부가 보인다.
-- 완료 프로젝트는 current_step이 마지막 단계이며 is_resume_point는 0이다.
SELECT b.studio_id, e.current_step, e.status AS enrollment_status,
       t.step_no, t.title AS step_title,
       (e.status = 'IN_PROGRESS' AND t.step_no = e.current_step) AS is_resume_point,
       a.attempt_id AS last_attempt_id, a.score AS last_score, a.verdict AS last_verdict,
       COALESCE(CHAR_LENGTH(a.submitted_answer) > 0, 0) AS has_saved_code,
       COALESCE(CHAR_LENGTH(a.feedback) > 0, 0) AS has_saved_feedback
FROM codekkang.cw_design_users u
JOIN codegang.projects p ON p.created_for = u.user_id
JOIN codekkang.studio_design_projects b ON b.project_id = p.project_id
JOIN codegang.user_projects e ON e.project_id = p.project_id AND e.user_id = u.user_id
JOIN codegang.project_steps t ON t.project_id = p.project_id
JOIN codegang.problems q ON q.project_id = p.project_id AND q.step_id = t.step_id
LEFT JOIN codegang.problem_attempts a ON a.attempt_id = (
    SELECT MAX(last_try.attempt_id) FROM codegang.problem_attempts last_try
    WHERE last_try.user_id = u.user_id AND last_try.problem_id = q.problem_id
)
WHERE u.legacy_user_id = @legacy_user_id AND (@studio_uuid IS NULL OR b.studio_id = @studio_uuid)
ORDER BY b.studio_id, t.step_no;

-- O4  학과 코딩 과제의 동일 답안 재제출 확인
-- 한 행은 한 사용자가 한 과제에 제출한 원문 바이트 기준 답안 하나다.
-- 과제 ID와 사용자·문제까지 묶은 뒤 저장된 코드에서 해시를 다시 계산한다.
-- 따라서 대응표에 없는 중복 채점 행도 exact_attempts와 graded_attempts에 잡힌다.
-- 같은 답 재제출 전후 mapped_attempt_id가 같고, 정상 채점 시 exact_attempts=1,
-- graded_attempts=1, mapping_matches=1이어야 한다. grade_points는 이 답안의 합계다.
-- 설계의 answer_hash는 공백 정규화 키이고 이 운영 재제출 키는 원문 키다.
SELECT s.assignment_id, bind.attempt_id AS mapped_attempt_id,
       COALESCE(s.code_hash = c.latest_code_hash, 0) AS is_selected_answer,
       COUNT(t.attempt_id) AS exact_attempts, COALESCE(SUM(t.status = 'GRADED'), 0) AS graded_attempts,
       SUM(CASE WHEN t.status = 'GRADED' THEN t.score END) AS grade_points,
       COALESCE(MAX(t.attempt_id = bind.attempt_id), 0) AS mapping_matches,
       COALESCE(MAX(CHAR_LENGTH(t.feedback) > 0), 0) AS has_feedback,
       COALESCE(MAX(t.test_result IS NOT NULL), 0) AS has_test_result
FROM codekkang.coursework_assignments c
JOIN codekkang.coursework_submissions s ON s.assignment_id = c.id
LEFT JOIN codekkang.cw_design_users u ON u.legacy_user_id = c.user_id
LEFT JOIN codekkang.cw_design_assignments m ON m.assignment_id = c.id
LEFT JOIN codekkang.cw_design_submissions bind
    ON bind.assignment_id = s.assignment_id AND bind.code_hash = s.code_hash
LEFT JOIN codegang.problem_attempts t ON t.problem_id = m.problem_id AND t.user_id = u.user_id
                                    AND UNHEX(SHA2(t.submitted_answer, 256)) = s.code_hash
WHERE c.user_id = @legacy_user_id AND (@assignment_uuid IS NULL OR c.id = @assignment_uuid)
GROUP BY s.assignment_id, s.code_hash, c.latest_code_hash, bind.attempt_id
ORDER BY s.assignment_id, bind.attempt_id;

-- O5  전환 범위 집계
-- 종류별 expected는 기존 저장소의 행 수, linked는 같은 학습자와 대상에 연결된 수다.
-- 과제 행은 발급 완료분만 세고, 제출 행은 미채점도 포함한다. 중복·본문·점수의
-- 완전한 대조는 저장소의 coursework_live verify와 studio_live verify가 수행한다.
SELECT 'studio_projects' AS record_type, COUNT(*) AS expected, COUNT(p.project_id) AS linked
FROM codekkang.studio_projects s
LEFT JOIN codekkang.cw_design_users u ON u.legacy_user_id = s.user_id
LEFT JOIN codekkang.studio_design_projects b ON b.studio_id = s.id
LEFT JOIN codegang.projects p ON p.project_id = b.project_id AND p.created_for = u.user_id
UNION ALL
SELECT 'issued_coursework', COUNT(*), COUNT(q.problem_id)
FROM codekkang.coursework_assignments c
LEFT JOIN codekkang.cw_design_users u ON u.legacy_user_id = c.user_id
LEFT JOIN codekkang.cw_design_assignments b ON b.assignment_id = c.id
LEFT JOIN codegang.projects p ON p.project_id = b.project_id AND p.created_for = u.user_id
LEFT JOIN codegang.problems q ON q.problem_id = b.problem_id AND q.project_id = p.project_id
WHERE c.snapshot_json IS NOT NULL
UNION ALL
SELECT 'coursework_submissions', COUNT(*), COUNT(t.attempt_id)
FROM codekkang.coursework_submissions s
JOIN codekkang.coursework_assignments c ON c.id = s.assignment_id
LEFT JOIN codekkang.cw_design_users u ON u.legacy_user_id = c.user_id
LEFT JOIN codekkang.cw_design_assignments b ON b.assignment_id = c.id
LEFT JOIN codekkang.cw_design_submissions m ON m.assignment_id = s.assignment_id AND m.code_hash = s.code_hash
LEFT JOIN codegang.problem_attempts t ON t.attempt_id = m.attempt_id
                                     AND t.problem_id = b.problem_id AND t.user_id = u.user_id;

ROLLBACK;
