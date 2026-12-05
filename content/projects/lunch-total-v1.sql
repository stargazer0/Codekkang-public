-- Published version 1. Changes to the lesson belong in a new version.
INSERT INTO project_versions (slug, version, title)
VALUES ('lunch-total', 1, '점심값 계산기')
ON DUPLICATE KEY UPDATE slug = VALUES(slug);

INSERT INTO steps (project_slug, version, step_id, title, code, concept, hint)
VALUES (
    'lunch-total', 1, 'sum-prices', '두 메뉴의 가격 더하기',
    'total = sum([3000, 4500])
print(total)',
    '리스트는 여러 값을 순서대로 담습니다. sum()은 리스트 안의 수를 모두 더해 합계를 구합니다.',
    '리스트의 첫 번째 값에 두 번째 값을 더해 보세요.'
)
ON DUPLICATE KEY UPDATE step_id = VALUES(step_id);

INSERT INTO questions (project_slug, version, question_id, step_id, prompt, choices_json, correct_index)
VALUES (
    'lunch-total', 1, 'total', 'sum-prices', '이 코드를 실행했을 때 두 메뉴의 합계는 얼마인가요?',
    JSON_ARRAY('4500원', '7500원', '9000원'), 1
)
ON DUPLICATE KEY UPDATE question_id = VALUES(question_id);
