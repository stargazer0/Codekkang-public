import asyncio
import json

import httpx
import pytest

from backend.app import studio_content as studio
from backend.app.integrations import coursework_ai as ai


CORE = 'def duration(values):\n    return sum(values)'
EXERCISE = {
    'concept': '반복문', 'concepts': ['반복문'], 'title': '공연의 재생 시간',
    'story': '음악 축제의 재생 목록으로 공연 시간을 분석합니다.', 'intent': '곡 길이의 합계를 반환합니다.',
    'signature': 'def duration(values):', 'solution': CORE, 'blank_line': 2,
    'tests': ['assert duration([]) == 0', 'assert duration([3]) == 3', 'assert duration([4, 2]) == 6'],
}


def provider(monkeypatch, results):
    requests = []

    def handle(request):
        body = json.loads(request.content)
        requests.append(body)
        return httpx.Response(200, json={
            'ok': True, 'step': body['step'], 'request_id': body['request_id'], 'result': results.pop(0),
            'meta': {'model': 'department-test', 'elapsed_sec': 1, 'cold_start': False, 'retried': 0, 'fake': False},
        })

    monkeypatch.setattr(studio, 'configured_client', lambda: ai.CourseworkClient(
        'https://coursework.test/ai', 'fixture', transport=httpx.MockTransport(handle)))
    return requests


def test_interest_creates_two_runnable_programs_and_hides_model_solutions(monkeypatch):
    requests = provider(monkeypatch, [EXERCISE])
    projects = asyncio.run(studio.generate_candidates('음악', 'BEGINNER', ['반복문']))
    assert len(projects) == 2 and len(requests) == 1
    assert '음악' in requests[0]['interest'] and requests[0]['recent_wrong_concepts'] == ['반복문']
    public = [studio.public_project(p) for p in projects]
    assert public[0]['title'] != public[1]['title']
    for p in public:
        assert '공연' in p['title'] and '음악' in p['reason']
        assert len(p['steps']) == 3 and p['steps'][1]['starterCode'].startswith('def duration')
        assert 'return sum(values)' not in json.dumps(p, ensure_ascii=False)
    clean = 'def clean_records(records):\n    out=[]\n    for x in records:\n        if x != -999:\n            out.append(x)\n    return out'
    goal = 'def goal_status(value, target):\n    return "도달" if value >= target else "미달"'
    window = 'def recent_records(records, limit):\n    out=[]\n    for i in range(max(0,len(records)-limit), len(records)):\n        out.append(records[i])\n    return out'
    change = 'def measure_change(current, previous):\n    return current - previous'
    for project, codes in zip(projects, ([clean, CORE, goal], [window, CORE, change])):
        for i, code in enumerate(codes):
            result = studio.check_step(project, i, code, codes[:i])
            assert result['passed'], result
        assert result['output'] == studio.public_project(project)['preview']['output']
        assert not studio.check_step(project, 2, codes[2], [codes[0], 'def duration(values):\n    return 100'])['passed']
    for invalid in ['def duration(values):\n    return 0', 'def duration(values):\n    import math',
                    'def duration(other, another):\n    return 0', 'def duration(:', 'def duration(v):\n    return True']:
        assert not studio.check_step(projects[0], 1, invalid, [clean])['passed']


def test_stage_one_checks_actual_pipeline_inputs_before_its_answer_is_locked(monkeypatch):
    provider(monkeypatch, [EXERCISE])
    monitor, tracker = asyncio.run(studio.generate_candidates('음악', 'BEGINNER'))
    partial_clean = ('def clean_records(records):\n    out=[]\n    for value in records:\n'
                     '        if value != -999 and value != 2:\n            out.append(value)\n    return out')
    assert not studio.check_step(monitor, 0, partial_clean, [])['passed']
    partial_recent = ('def recent_records(records, limit):\n    out=[]\n'
                      '    for i in range(max(0, len(records)-limit), len(records)):\n'
                      '        if records[i] != 4:\n            out.append(records[i])\n    return out')
    assert not studio.check_step(tracker, 0, partial_recent, [])['passed']


def test_invalid_pipeline_shape_repaired_once_with_reason(monkeypatch):
    invalid = {**EXERCISE, 'signature': 'def duration(x):', 'solution': 'def duration(x):\n    return x',
               'tests': ['assert duration(3)==3', 'assert duration(1)==1', 'assert duration(2)==2']}
    requests = provider(monkeypatch, [invalid, EXERCISE])
    projects = asyncio.run(studio.generate_candidates('음악', 'INTERMEDIATE', []))
    assert len(projects) == 2 and '검증 실패' in requests[1]['interest'] and '정수 리스트' in requests[1]['interest']
    requests = provider(monkeypatch, [invalid, invalid])
    with pytest.raises(ai.CourseworkError):
        asyncio.run(studio.generate_candidates('음악', 'INTERMEDIATE', []))
    assert len(requests) == 2


def test_learner_sees_exact_scoring_condition_and_weight_when_model_prose_omits_them(monkeypatch):
    exercise = {
        **EXERCISE, 'story': '홈런 기록을 점수로 바꿉니다.', 'intent': '반복문을 연습합니다.',
        'solution': 'def duration(values):\n    total=0\n    for v in values:\n        if v >= 3:\n'
                    '            total += v * 5\n    return total', 'blank_line': 2,
        'tests': ['assert duration([])==0', 'assert duration([3])==15', 'assert duration([4, 2])==20'],
    }
    provider(monkeypatch, [exercise])
    project = asyncio.run(studio.generate_candidates('야구', 'BEGINNER'))[0]
    rule = studio.public_project(project)['steps'][1]['instructions']
    assert '각 기록 ≥ 3' in rule and '각 기록 × 5' in rule and '합산' in rule
    assert '홈런' in rule and 'total +=' not in rule
