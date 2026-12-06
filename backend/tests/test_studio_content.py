import asyncio
import json

import httpx
import pytest

from backend.app import studio_content as studio
from backend.app.integrations import coursework_ai as ai
from backend.tests.ai_stub import studio_review_result


CORE = 'def duration(values):\n    return sum(values)'
EXERCISE = {
    'concept': '반복문', 'concepts': ['반복문'], 'title': '공연의 재생 시간',
    'story': '음악 축제의 재생 목록으로 공연 시간을 분석합니다.', 'intent': '곡 길이의 합계를 반환합니다.',
    'signature': 'def duration(values):', 'solution': CORE, 'blank_line': 2,
    'tests': ['assert duration([]) == 0', 'assert duration([3]) == 3', 'assert duration([4, 2]) == 6'],
}
LONGEST = {
    **EXERCISE, 'title': '공연에서 가장 긴 곡', 'intent': '가장 긴 곡의 길이 또는 0을 반환합니다.',
    'signature': 'def longest(values):', 'solution': 'def longest(values):\n    return max(values) if values else 0',
    'tests': ['assert longest([])==0', 'assert longest([3])==3', 'assert longest([4, 2])==4'],
}


def provider(monkeypatch, results, reviewer=studio_review_result):
    requests = []

    def handle(request):
        body = json.loads(request.content)
        if body["step"] == "grade":
            result = reviewer(body)
        else:
            requests.append(body)
            result = results.pop(0)
            if isinstance(result, httpx.Response):
                return result
            concept = result['concept'] if body['concept'] == 'auto' else body['concept']
            result = {**result, 'concept': concept, 'concepts': [concept]}
        return httpx.Response(200, json={
            'ok': True, 'step': body['step'], 'request_id': body['request_id'],
            'result': result,
            'meta': {'model': 'department-test', 'elapsed_sec': 1, 'cold_start': False, 'retried': 0, 'fake': False},
        })

    monkeypatch.setattr(studio, 'configured_client', lambda: ai.CourseworkClient(
        'https://coursework.test/ai', 'fixture', transport=httpx.MockTransport(handle)))
    return requests


def test_interest_creates_two_runnable_programs_and_hides_model_solutions(monkeypatch):
    requests = provider(monkeypatch, [EXERCISE, LONGEST])
    projects = asyncio.run(studio.generate_candidates('음악', 'BEGINNER', ['반복문']))
    assert len(projects) == 2 and len(requests) == 2
    assert requests[0]['interest'] == '음악' and requests[0]['recent_wrong_concepts'] == ['반복문']
    public = [studio.public_project(p) for p in projects]
    assert public[0]['title'] != public[1]['title']
    for p, exercise in zip(public, [EXERCISE, LONGEST]):
        assert '공연' in p['title'] and '음악' in p['reason']
        assert len(p['steps']) == 3 and p['steps'][1]['starterCode'].startswith(exercise['signature'])
        assert exercise['solution'].splitlines()[1].strip() not in json.dumps(p, ensure_ascii=False)
    for project, exercise in zip(projects, [EXERCISE, LONGEST]):
        for index in range(3):
            check = studio.check_step(project, index, exercise["solution"], [exercise["solution"]] * index)
            assert check["passed"]
        assert check["output"] == studio.public_project(project)["preview"]["output"]
    for invalid in ["def duration(values): return 0", "def duration(values): import math",
                    "def duration(other, another): return 0", "def duration(:", "def duration(v): return True"]:
        assert not studio.check_step(projects[0], 2, invalid, [CORE, CORE])["passed"]


def test_unusable_result_retried_with_clean_interest(monkeypatch):
    invalid = {**EXERCISE, 'signature': 'def duration(x):', 'solution': 'def duration(x):\n    return 0',
               'tests': ['assert duration(3)==0', 'assert duration(1)==0', 'assert duration(2)==0']}
    requests = provider(monkeypatch, [invalid, EXERCISE, LONGEST])
    projects = asyncio.run(studio.generate_candidates('음악', 'INTERMEDIATE', []))
    assert len(projects) == 2 and all(request['interest'] == '음악' for request in requests)
    requests = provider(monkeypatch, [invalid] * studio.MAX_CANDIDATE_ATTEMPTS)
    with pytest.raises(ai.CourseworkError):
        asyncio.run(studio.generate_candidates('음악', 'INTERMEDIATE', []))
    assert len(requests) == studio.MAX_CANDIDATE_ATTEMPTS


def test_learner_sees_exact_scoring_condition_and_weight_when_model_prose_omits_them(monkeypatch):
    exercise = {
        **EXERCISE, 'story': '홈런 기록을 점수로 바꿉니다.', 'intent': '반복문을 연습합니다.',
        'solution': 'def duration(values):\n    total=0\n    for v in values:\n        if v >= 3:\n'
                    '            total += v * 5\n    return total', 'blank_line': 2,
        'tests': ['assert duration([])==0', 'assert duration([3])==15', 'assert duration([4, 2])==20'],
    }
    provider(monkeypatch, [exercise, LONGEST])
    project = asyncio.run(studio.generate_candidates('야구', 'BEGINNER'))[0]
    rule = studio.public_project(project)['steps'][1]['instructions']
    assert '각 기록 ≥ 3' in rule and '각 기록 × 5' in rule and '합산' in rule
    assert '홈런' in rule and 'total +=' not in rule
