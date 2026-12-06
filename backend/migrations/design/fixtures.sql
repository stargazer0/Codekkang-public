INSERT INTO codegang_test.users (user_id, email, password_hash, nickname, role, level, level_test_taken, has_interest, interest_text,
                   current_streak, longest_streak, last_study_date, status) VALUES
 (1, 'admin@test.com',  '$2b$12$WOXHzvH7fWVXkIOcIcgO7ehRo/1KOR0FnplvjnqSOVDE29FyTJgsS', '테스트관리자', 'ADMIN',   NULL,           FALSE, FALSE, NULL,            0, 0, NULL, 'ACTIVE'),
 (2, 'new@test.com',    '$2b$12$WOXHzvH7fWVXkIOcIcgO7ehRo/1KOR0FnplvjnqSOVDE29FyTJgsS', '초급자_관심사없음', 'LEARNER', 'BEGINNER', FALSE, FALSE, NULL,         0, 0, NULL, 'ACTIVE'),
 (3, 'begin@test.com',  '$2b$12$WOXHzvH7fWVXkIOcIcgO7ehRo/1KOR0FnplvjnqSOVDE29FyTJgsS', '초급자_연속중', 'LEARNER', 'BEGINNER',     TRUE,  TRUE,  '게임',          3, 3, CURDATE() - INTERVAL 1 DAY, 'ACTIVE'),
 (4, 'mid@test.com',    '$2b$12$WOXHzvH7fWVXkIOcIcgO7ehRo/1KOR0FnplvjnqSOVDE29FyTJgsS', '중급자_연속끊김', 'LEARNER', 'INTERMEDIATE', TRUE, TRUE, '지하철 길찾기', 5, 7, CURDATE() - INTERVAL 3 DAY, 'ACTIVE'),
 (5, 'social@test.com', NULL,  '고급자_소셜전용', 'LEARNER', 'ADVANCED', TRUE,  TRUE,  '주식 차트',     1, 1, CURDATE(), 'ACTIVE'),
 (6, 'bye@test.com',    '$2b$12$WOXHzvH7fWVXkIOcIcgO7ehRo/1KOR0FnplvjnqSOVDE29FyTJgsS', '탈퇴회원', 'LEARNER', 'BEGINNER',     TRUE,  FALSE, NULL,            0, 2, CURDATE() - INTERVAL 30 DAY, 'WITHDRAWN');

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
