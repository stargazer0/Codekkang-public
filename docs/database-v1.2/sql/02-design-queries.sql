-- 코드깡 | v1.2 설계의 업무별 SQL
-- 자료 기준 2026-12-06 · MariaDB 11.4 · backend/queries/design.sql
--
-- 설계서 Q1~Q14를 구현한 저장소의 검증용 문장 모음이다. 각 업무 제목 아래
-- 독립된 문장이 있다. 복사할 때 /* ... */ 안의 SQL만 선택하고 PyMySQL의
-- cursor.execute(sql, params)로 실행한다. %(user_id)s 등의 값은 바인딩한다.
-- 실행 예: codegang_test DB에서 Q1.profile에 {"user_id": 4}를 전달한다.
-- 파일 전체를 열거나 가져오기만 하면 DB를 읽거나 변경하는 문장이 실행되지 않는다.
-- codegang_test에서 업무 시나리오를 실행하는 명령은 다음과 같다.
--   python -m backend.tests.design.check_queries
-- 테스트 실행에는 저장소와 시드된 별도 시험 DB, DESIGN_TEST_DB_PASSWORD가 필요하다.
--
-- Q2·Q3은 사건당 1회 집계한다. 재시도 시 동일 사건을 다시 누적하지 않도록
-- 호출자가 채점 완료 전이를 확인한다. Q10·Q11·Q13은 같은 사용자의 변경을
-- 직렬화할 때 잠금과 후속 조회·쓰기를 같은 트랜잭션에서 실행한다.
-- Q10·Q12는 팀 설계에서 지정한 후보 선택·채점 재사용 정책의 예시다.
-- 실제 운영의 스튜디오 보관함과 과제별 동일 제출 조회는 03-operational-queries.sql에 있다.


-- Q1  생성 입력과 복습 개념

-- name: Q1.profile
/*
SELECT level, level_test_taken, has_interest, interest_text
FROM users WHERE user_id = %(user_id)s;
*/

-- name: Q1.review
/*
SELECT c.concept_id, c.name, COALESCE(w.wrong_count, 0) AS wrong_count
FROM concepts c
LEFT JOIN user_weak_concepts w ON w.concept_id = c.concept_id AND w.user_id = %(user_id)s AND w.is_resolved = FALSE
LEFT JOIN user_vocab v ON v.concept_id = c.concept_id AND v.user_id = %(user_id)s AND v.status = 'REVIEW'
WHERE w.user_id IS NOT NULL OR v.user_id IS NOT NULL
ORDER BY wrong_count DESC, c.concept_id
LIMIT 5;
*/

-- Q2  오답 개념 누적

-- name: Q2.record_wrong
/*
INSERT INTO user_weak_concepts (user_id, concept_id)
VALUES (%(user_id)s, %(concept_id)s)
ON DUPLICATE KEY UPDATE wrong_count = wrong_count + 1, is_resolved = FALSE, last_wrong_at = NOW();
*/

-- Q3  날짜별 풀이 집계

-- name: Q3.record_graded
-- 채점 완료 한 건당 호출하며 판정 CORRECT만 정답으로 센다.
/*
INSERT INTO daily_study (user_id, study_date, problems_solved, problems_correct)
VALUES (%(user_id)s, CURDATE(), 1, %(verdict)s = 'CORRECT')
ON DUPLICATE KEY UPDATE problems_solved = problems_solved + 1,
                        problems_correct = problems_correct + VALUES(problems_correct);
*/

-- Q4  연속 학습일 갱신

-- name: Q4.study_today
-- MariaDB 단일 테이블 UPDATE에서 대입 순서는 longest, current, date다.
/*
UPDATE users SET
    longest_streak = GREATEST(longest_streak, CASE last_study_date
        WHEN CURDATE() THEN current_streak WHEN CURDATE() - INTERVAL 1 DAY THEN current_streak + 1 ELSE 1 END),
    current_streak = CASE last_study_date
        WHEN CURDATE() THEN current_streak WHEN CURDATE() - INTERVAL 1 DAY THEN current_streak + 1 ELSE 1 END,
    last_study_date = CURDATE()
WHERE user_id = %(user_id)s;
*/

-- Q5  최근 30일 학습량

-- name: Q5.daily
/*
SELECT study_date, problems_solved, ROUND(problems_correct * 100 / NULLIF(problems_solved, 0)) AS correct_rate,
       quizzes_taken, ROUND(quiz_score_sum / NULLIF(quizzes_taken, 0)) AS quiz_avg, vocab_reviewed
FROM daily_study
WHERE user_id = %(user_id)s AND study_date BETWEEN CURDATE() - INTERVAL 29 DAY AND CURDATE()
ORDER BY study_date;
*/

-- Q6  현재·최장 연속 학습일

-- name: Q6.streak
/*
SELECT CASE WHEN last_study_date BETWEEN CURDATE() - INTERVAL 1 DAY AND CURDATE()
            THEN current_streak ELSE 0 END AS streak, longest_streak
FROM users WHERE user_id = %(user_id)s;
*/

-- Q7  소셜 계정 조회

-- name: Q7.social_account
/*
SELECT u.user_id, u.nickname, u.role, u.status
FROM social_accounts s JOIN users u ON u.user_id = s.user_id
WHERE s.provider = %(provider)s AND s.provider_user_id = %(provider_user_id)s;
*/

-- Q8  AI 호출 통계

-- name: Q8.ai_stats
/*
SELECT prompt_type, COUNT(*) AS calls, ROUND(SUM(is_valid = FALSE) * 100 / COUNT(*), 1) AS fail_rate,
       ROUND(AVG(latency_ms)) AS avg_ms
FROM ai_logs
WHERE created_at BETWEEN NOW() - INTERVAL 7 DAY AND NOW()
GROUP BY prompt_type ORDER BY prompt_type;
*/

-- Q9  미검수 개념 목록

-- name: Q9.unverified
/*
SELECT concept_id, name, summary, created_at FROM concepts
WHERE source = 'AI' AND is_verified = FALSE ORDER BY created_at, concept_id;
*/

-- Q10  다음 프로젝트 선택·배정·복습

-- name: Q10.lock
/*
SELECT user_id FROM users WHERE user_id = %(user_id)s FOR UPDATE;
*/

-- name: Q10.next_project
/*
SELECT p.project_id, p.source, p.title
FROM projects p JOIN users u ON u.user_id = %(user_id)s
WHERE p.status = 'READY'
  AND ((p.source = 'AI' AND p.created_for = u.user_id) OR (p.source = 'POOL' AND p.level = u.level))
  AND NOT EXISTS (SELECT 1 FROM user_projects up WHERE up.user_id = u.user_id AND up.project_id = p.project_id)
ORDER BY (p.source = 'AI') DESC, (p.topic = u.interest_text) DESC,
    (SELECT COUNT(*) FROM project_concepts pc
     JOIN user_weak_concepts w ON w.concept_id = pc.concept_id AND w.user_id = u.user_id AND w.is_resolved = FALSE
     WHERE pc.project_id = p.project_id) DESC, p.ready_at, p.project_id
LIMIT 1;
*/

-- name: Q10.assign
-- next_project 결과로만 신규 배정한다.
/*
INSERT INTO user_projects (user_id, project_id) VALUES (%(user_id)s, %(project_id)s);
*/

-- name: Q10.review
-- 신규 후보가 없으면 가장 오래전에 완료한 같은 수준의 POOL을 복습한다.
-- 기존 이력의 user_project_id를 반환하므로 중복 배정이나 진행도 초기화가 필요 없다.
/*
SELECT up.user_project_id, p.project_id, p.source, p.title
FROM user_projects up JOIN projects p ON p.project_id = up.project_id JOIN users u ON u.user_id = up.user_id
WHERE up.user_id = %(user_id)s AND up.status = 'COMPLETED'
  AND p.status = 'READY' AND p.source = 'POOL' AND p.level = u.level
ORDER BY COALESCE(up.completed_at, up.started_at), up.user_project_id LIMIT 1;
*/

-- Q11  맞춤 프로젝트 생성 예약과 발행

-- name: Q11.lock
/*
SELECT user_id FROM users WHERE user_id = %(user_id)s FOR UPDATE;
*/

-- name: Q11.inflight
/*
SELECT COUNT(*) AS generating FROM projects WHERE created_for = %(user_id)s AND status = 'GENERATING';
*/

-- name: Q11.reserve
-- 생성 중인 행이 없으면 예약한다. 이 트랜잭션을 커밋한 뒤 AI를 호출한다.
/*
INSERT INTO projects (source, created_for, topic, is_random_topic, level, prompt_input, status)
SELECT 'AI', u.user_id, %(topic)s, %(is_random_topic)s, u.level, %(prompt_input_json)s, 'GENERATING'
FROM users u WHERE u.user_id = %(user_id)s
  AND NOT EXISTS (SELECT 1 FROM projects p WHERE p.created_for = u.user_id AND p.status = 'GENERATING');
*/

-- name: Q11.publish
-- 검증된 단계·문제·개념을 저장하는 트랜잭션에서 마지막에 READY로 바꾼다.
/*
UPDATE projects SET title = %(title)s, overview = %(overview)s, full_code = %(full_code)s,
                    status = 'READY', ready_at = NOW()
WHERE project_id = %(project_id)s AND created_for = %(user_id)s AND source = 'AI' AND status = 'GENERATING';
*/

-- Q12  동일 답안 채점 재사용

-- name: Q12.reusable_grade
-- 앞뒤/줄 끝 공백을 정리한 답안을 바인딩한다. 재사용 범위는 같은 문제의 모든 학습자다.
/*
SELECT score, verdict, grading_detail, feedback
FROM problem_attempts
WHERE problem_id = %(problem_id)s AND answer_hash = SHA2(%(normalized_answer)s, 256) AND status = 'GRADED'
ORDER BY graded_at DESC, attempt_id DESC LIMIT 1;
*/

-- Q13  힌트 번호·저장

-- name: Q13.lock
/*
SELECT user_id FROM users WHERE user_id = %(user_id)s FOR UPDATE;
*/

-- name: Q13.next_hint
/*
SELECT COALESCE(MAX(hint_no), 0) + 1 AS next_hint_no FROM problem_hints
WHERE user_id = %(user_id)s AND problem_id = %(problem_id)s;
*/

-- name: Q13.default_hint
/*
SELECT default_hint FROM problems WHERE problem_id = %(problem_id)s;
*/

-- name: Q13.save
-- AI 응답을 먼저 기다리고(3초 제한) 저장 트랜잭션에서 잠금·번호 조회 후 실행한다.
-- 기본 힌트가 비어 있으면 DEFAULT 행을 만들지 않는다.
/*
INSERT INTO problem_hints (problem_id, user_id, hint_no, answer_snapshot, source, hint_text)
SELECT p.problem_id, %(user_id)s, %(hint_no)s, %(answer_snapshot)s, %(source)s,
       CASE WHEN %(source)s = 'DEFAULT' THEN p.default_hint ELSE %(ai_hint)s END
FROM problems p WHERE p.problem_id = %(problem_id)s AND
    ((%(source)s = 'DEFAULT' AND p.default_hint IS NOT NULL) OR (%(source)s = 'AI' AND %(ai_hint)s IS NOT NULL));
*/

-- Q14  실행기 입력 조회와 테스트 결과 저장

-- name: Q14.problem
/*
SELECT problem_type, function_signature, blank_line, code_template, tests, rubric, intent
FROM problems WHERE problem_id = %(problem_id)s;
*/

-- name: Q14.test_result
/*
UPDATE problem_attempts SET test_result = %(test_result_json)s
WHERE attempt_id = %(attempt_id)s AND status = 'GRADING';
*/
