"""
AI 연동 계층 (Qwen Coder 등 OpenAI 호환 LLM 서버)

    client.py   서버 호출 · JSON 파싱 · 서버가 꺼졌을 때 빠르게 포기(쿨다운)
    prompts.py  프롬프트 (튜닝할 때 고칠 곳)
    coach.py    말로 설명하기 LLM 채점 (실패하면 규칙 기반으로 대체)
    hints.py    코드 과제 AI 힌트 (실패하면 과제 기본 힌트로 대체)

설정은 .env 의 AI_ENGINE / AI_BASE_URL / AI_MODEL (app/config.py 참고).
"""
