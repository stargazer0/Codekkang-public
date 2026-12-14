# 학과 서버 AI 대기 프로그램

학과 서버(campus-server, 계정 example-user)의 `~/codekkang-ai`에서 실행하는 코드입니다. 백엔드의 `POST /ai` 요청을 팀 포트 18080에서 받아 Qwen3.8-27B(UD-Q4_K_M)로 출제·채점하고 JSON으로 돌려줍니다.

| 파일 | 역할 |
| --- | --- |
| `ai_server.py` | 대기 프로그램. 키·요청 값 검사, 모델 서버 관리, 형식 검사와 1회 재요청, 요청·응답 기록 |
| `service_prompts.py` | 시스템 프롬프트 6개(generate·topic·rubric·grade·define·quiz)와 사용자 메시지 조립, 모델 출력 형식 검사 |
| `fake_ai.py` | GPU·모델 없이 응답 형식만 맞춘 가짜 AI (`--fake`) |
| `client_check.py` | 백엔드 흐름을 흉내 내 네 단계를 이어서 보내는 점검 클라이언트 |
| `start.sh` · `stop.sh` | 대기 프로그램 띄우기·내리기 |

학과 서버는 패키지 설치가 금지되어 있어 Python 3.9 표준 라이브러리만 씁니다. `client_check.py`만 `requests`를 씁니다.

## 동작 방식

- 대기 프로그램은 평소 CPU만 씁니다. 요청이 오면 GPU에 llama-server를 띄우고, 60초 동안 요청이 없으면 내려서 GPU를 반납합니다.
- 띄우기 전에 `nvidia-smi`로 GPU 0번을 확인하고, 다른 팀 프로세스가 있으면 1번을 확인합니다. 둘 다 쓰고 있으면 띄우지 않고 `gpu_busy`(503)를 돌려줍니다. 한 번 띄운 모델은 내릴 때까지 그 GPU 에 있습니다.
- llama-server는 TCP 포트를 열지 않고 유닉스 소켓(`run/llama.sock`, 권한 700)으로만 받습니다. 외부에 열린 포트는 18080 하나입니다.
- 동시 슬롯 4개(컨텍스트 32768, 슬롯당 8192 토큰), 요청 하나의 처리 제한은 110초입니다.
- 시스템 프롬프트는 학과 서버가 보관하고, 백엔드는 단계별 값만 보냅니다. `generate`·`topic`에는 서버가 문제 유형(20종)·프로젝트 유형(15종) 중 하나를 넣어 출제가 한쪽으로 쏠리지 않게 합니다. 이미 나온 유형은 빼고 남은 것 중에서 무작위로 고르고, 모두 한 번씩 나오면 다시 채웁니다(서버 전체 기준). 남은 유형은 `logs/shape_bag.json`에 남아 재시작해도 이어지고, 고른 유형은 받은 요청 기록의 `_shape`에 남습니다.
- 재생성 요청에 `repair_feedback`(1~700자)이 있으면 문제 유형을 새로 뽑지 않고, 관심사·연습 개념은 그대로 둔 채 검증 사유를 해결하게 합니다. 서버 기록에는 사유 본문 대신 `repair_feedback_supplied: true`만 남깁니다.
- 문제는 제약 없는 Python 3.9 로 출제합니다. 정답 검증과 학습자 코드 실행은 AWS 의 격리 runner 가 진짜 파이썬으로 합니다(코드깡_AWS_코드실행기_도입_작업정리 문서). 간이 실행기용 계약(`SYS_STUDIO_REPAIR`, [학과 서버 패치](../department/studio-repair-feedback.patch))은 runner 전환과 함께 뺐습니다.

| 단계 | 하는 일 | temperature | max_tokens |
| --- | --- | --- | --- |
| `generate` | 초급(빈칸)·중급(함수) 문제 출제 | 0.7 | 2000 |
| `topic` | 고급 프로젝트 주제 출제 | 0.7 | 1600 |
| `rubric` | 채점 기준 생성 | 0.0 | 800 |
| `grade` | 학습자 답안 채점 | 0.0 | 3000 (프로젝트 4000) |
| `define` | 개념 사전에 없는 단어의 사전 항목 생성 | 0.2 | 800 |
| `quiz` | 개념 퀴즈(말로 설명하기) 채점 | 0.0 | 600 |

`generate` 응답에는 간단한 힌트 1개, `topic` 응답에는 3단계 힌트 3개(1→3단계로 갈수록 구체적)가 `hints` 목록으로 들어 있습니다. 출제할 때 미리 만들어 두는 힌트라, 백엔드는 문제와 함께 저장해 두었다가 학습자가 누를 때 바로 보여 주면 됩니다(AI 를 다시 부르지 않음). 서버는 힌트 개수가 맞는지, 정답 코드 줄을 그대로 담지 않았는지 검사합니다.

`define` 은 `term`(1~40자)과 선택 값 `context`·`level`·`known_names`(기존 사전 이름 목록)를 받아 `{is_term, name, section, summary, description, example}` 을 돌려줍니다. 파이썬 용어가 아니면 `is_term: false` 와 빈 문자열들입니다. 같은 개념이 `known_names` 에 있으면 `name` 에 그 이름을 그대로 써서 백엔드가 중복 저장을 막을 수 있게 합니다. 서버는 `section` 값과 글자 수, `example` 의 파이썬 문법을 검사합니다.

`quiz` 는 `prompt`·`checklist`(1~10개)·`model_answer`·`explanation` 을 받아 백엔드 `words_speech` 가 쓰는 형식 `{covered, structure(0~20), accuracy(0~15), delivery(0~15), strength, improvement}` 를 그대로 돌려줍니다. 체크리스트 50점은 백엔드가 `covered` 로 계산합니다.

## 저장소에 없는 것

아래는 서버에만 두고 저장소에 올리지 않습니다.

| 경로 | 내용 |
| --- | --- |
| `.ai_key` | API 키 (권한 600). 환경 변수 `CODEKKANG_API_KEY`로 대신할 수 있습니다 |
| `logs/` | 실행 로그, 받은 요청·응답(`received/`, 최근 3000건), 형식이 어긋난 출력(`invalid/`) |
| `run/` | llama-server 소켓 |
| `llama.cpp/` | `build/bin/llama-server` 빌드 |
| `models/` | `qwen3.8-27b-UD-Q4_K_M/Qwen3.8-27B-UD-Q4_K_M.gguf` |

## 실행

서버의 `~/codekkang-ai`에서 실행합니다.

```sh
./start.sh            # 실제 모델 (GPU 0번, 쓰고 있으면 1번)
./start.sh --fake     # 가짜 AI. 응답 meta 에 "fake": true 가 붙습니다
./stop.sh
curl -s http://127.0.0.1:18080/health
```

점검 클라이언트는 키를 환경 변수로 받습니다.

```sh
CODEKKANG_API_KEY=... python3 client_check.py http://127.0.0.1:18080
```

설정은 환경 변수로 바꿉니다.

| 변수 | 기본값 | 뜻 |
| --- | --- | --- |
| `CODEKKANG_GPU` | `0,1` | 확인할 GPU 순서. 모델을 띄울 때마다 앞에서부터 확인해 처음으로 비어 있는 GPU 를 쓴다 |
| `CODEKKANG_PORT` | `18080` | 팀 포트. 다른 포트는 쓰지 않습니다 |
| `CODEKKANG_GPU_POLICY` | `strict` | `strict`는 다른 프로세스가 하나라도 있으면 띄우지 않음, `memory`는 여유 메모리만 봄 |
| `CODEKKANG_NEED_MB` | `20000` | `memory` 정책에서 필요한 여유 메모리 |
| `CODEKKANG_IDLE_SEC` | `60` | 이 시간 동안 요청이 없으면 모델을 내림 |
| `CODEKKANG_DEADLINE_SEC` | `110` | 요청 하나의 처리 제한 |
| `CODEKKANG_API_KEY` | (없음) | 키 파일 대신 쓸 API 키 |

## 배포

이 폴더의 파일을 서버 `~/codekkang-ai`에 복사한 뒤 `./stop.sh && ./start.sh`로 다시 띄웁니다. 서버에서 직접 고쳤다면 같은 변경을 이 폴더에도 커밋해 두 곳을 맞춥니다.
