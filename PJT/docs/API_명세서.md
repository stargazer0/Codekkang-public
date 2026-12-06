# 코드깡 API 명세서 (초안 v0.4)

> 프론트엔드가 현재 호출하고 기대하는 요청/응답 형식을 정리한 문서입니다. 백엔드(FastAPI + MariaDB) 개발 시 이 형식을 기준으로 맞춰 주세요.
> 형식을 바꿔야 하면 이 문서를 고쳐서 공유해 주세요. 프론트도 그에 맞춰 수정합니다.
> 응답 예시는 프론트 개발용 임시 값(`src/js/mock/`)과 같습니다.

- 작성일: 2026-12-05 (v0.3) · 수정: 2026-12-06 (v0.4)
- 프론트 기준 경로: `src/js/` (`app.js`, `learn.js`, `coach.js`, `mentor.js`, `interest.js`, `onboarding.js`, `admin.js`)

## 목차

- [★ 백엔드 작업 목록 (v0.3 종합)](#-백엔드-작업-목록-v03-종합)
- [공통 규칙](#공통-규칙)
- [User 객체](#user-객체)
- [공통 보상 필드](#공통-보상-필드)
- [엔드포인트 요약](#엔드포인트-요약)
- [공통](#공통)
- [1. 인증 (Auth)](#1-인증-auth)
- [2. 사용자 / 프로필](#2-사용자--프로필)
- [3. 홈 · 마이룸 · 퀘스트 · 상점](#3-홈--마이룸--퀘스트--상점)
- [4. 코드 실행 · 퀴즈 · 과제 · 힌트](#4-코드-실행--퀴즈--과제--힌트)
- [5. 오답 노트](#5-오답-노트)
- [6. 개념 단어장](#6-개념-단어장)
- [7. 알고리즘 / 자료구조 레슨](#7-알고리즘--자료구조-레슨)
- [8. 설계 시뮬레이터](#8-설계-시뮬레이터)
- [9. 가상 프로젝트 (Top-down)](#9-가상-프로젝트-top-down)
- [10. 깡교수님 코치 · 레벨 테스트 · 말로 설명하기](#10-깡교수님-코치--레벨-테스트--말로-설명하기)
- [11. 하루 3제](#11-하루-3제)
- [12. 관리자](#12-관리자)

## ★ 백엔드 작업 목록 (v0.3 종합)

프론트에 새로 들어간 기능과, 그 기능에 백엔드가 해줘야 하는 일을 한곳에 모았습니다. 자세한 형식은 각 엔드포인트 항목을 보세요.

| # | 프론트 기능 | 백엔드가 할 일 | 관련 API | 상태 |
|---|---|---|---|---|
| 1 | **회원가입 직후 맞춤 설정 흐름**: 튜토리얼(코드깡 소개·사용법) → 레벨 테스트 → 관심사 고르기 → 관심사 맞춤 가상 프로젝트 | 튜토리얼은 프론트만. 회원가입 응답의 User 에 `placement_done=false`, `has_interest=false` 로 내려주기 | `POST /api/auth/register`, `GET/POST /api/placement`, `POST /api/user/interest` | 기존 + 신규 |
| 2 | **관심사** (최대 3개, 직접 입력 가능, 건너뛰면 랜덤) | User 에 `has_interest`, `interest_text` 추가 · 추천 주제 목록 · 저장 API | `GET /api/interests/topics`, `POST /api/user/interest` | **신규** |
| 3 | **가상 프로젝트가 관심사 주제로 생성** (관심사 없으면 랜덤 주제) | 생성 시 DB 의 `interest_text` 로 주제 결정, 없으면 `interest_topics` 에서 랜덤. 응답에 `topic` 추가. 요청의 `theme` 은 더 이상 보내지 않음 | `POST /api/projects/generate` | **변경** |
| 4 | **틀린 개념 → 개념 단어장 자동 추가** (일종의 오답 노트) | 퀴즈 · 하루 3제 · 코드 과제를 틀리면 그 개념을 회원의 단어장에 추가(이미 있으면 틀린 횟수 +1). 채점 응답에 `vocab_added` 추가, 단어에 `wrong` 정보 추가 | `POST /api/quiz/check`, `POST /api/daily/answer`, `POST /api/tasks/{task_id}/submit`, `GET /api/vocab` | **변경** |
| 5 | **관리자 페이지는 관리자 계정만** | `GET /api/user/me` 의 `is_admin` 을 DB `users.role = 'ADMIN'` 으로 판단. `/api/admin/*` 는 관리자 아니면 403 | `/api/admin/*`, `GET /api/user/me` | 기존 (확인) |
| 6 | AI 작업 로딩 표시 (문제 생성 · 채점 · 분석 · 힌트) | 없음 (프론트가 요청~응답 동안 표시). 단, AI 응답이 늦으면 타임아웃 시 `detail` 로 안내 문구 | AI 관련 API 전부 | 프론트만 |
| 7 | 바탕화면 깡교수님: 첫 접속 5초 인사, 누르면 상황별 도움말 / 깡교수님 멘토 버튼은 작업 표시줄로 | 없음 (멘토 질문은 기존 `POST /api/mentor`) | `POST /api/mentor` | 프론트만 |
| 8 | 마이룸 '출석하기' 버튼 · 프로필 '기본 캐릭터(깡냥이)로' 버튼 · 프로필 관심사 변경 삭제 | 없음 (출석은 학습 시 자동 인정, `attendance` 필드 그대로) | - | 프론트만 |
| 9 | **[v0.4] 난이도별 문제 형태** — 초급: 한 줄 빈칸 / 중급: 함수 빈칸 (기존 그대로) / **고급: 관심사 주제 + 주제에 맞는 요구사항** | `level=3` 생성 시 AI 가 주제에 맞는 요구사항 목록을 만들어 응답 `requirements` 로 내려주기. 프로젝트 상세에도 저장된 `topic` · `requirements` 포함 (초급 · 중급은 `null`) | `POST /api/projects/generate`, `GET /api/projects/{project_id}` | **변경** |

### 회원가입 직후 호출 순서

```
POST /api/auth/register            → token, user(placement_done=false, has_interest=false)
  (튜토리얼: 프론트만, 6장)
GET  /api/placement                → 레벨 테스트 문제
POST /api/placement                → 수준 판정, user.placement_done=true
GET  /api/interests/topics         → 추천 주제
POST /api/user/interest            → { interest_text: "게임, 축구 경기 기록" }  (건너뛰면 호출 안 함 = 랜덤 주제)
  (가상 프로젝트 창 열림)
POST /api/projects/generate        → { level } → topic: { text: "게임", source: "interest" }
```

## 공통 규칙

| 항목 | 내용 |
|---|---|
| Base URL | 개발: 프론트 개발 서버가 `/api/*` 를 백엔드로 프록시 (`BACKEND_URL`), 또는 `src/js/config.js` 의 `API_BASE_URL` |
| 형식 | 요청/응답 모두 `application/json; charset=utf-8` (UTF-8, 한글 그대로) |
| 인증 | 로그인/회원가입 응답의 `token` 을 `Authorization: Bearer <token>` 헤더로 전송. 프론트는 localStorage `pystep_token` 에 저장 |
| 인증 표기 | **불필요** = 토큰 없이 호출 / **사용자** = 로그인 필요 / **관리자** = 로그인 + 관리자 권한 |
| 날짜 | 날짜 `YYYY-MM-DD`, 일시 `YYYY-MM-DDTHH:MM:SS` (서버 로컬 시각, KST) |
| CORS | 프론트와 다른 origin 으로 직접 호출할 경우 백엔드에서 CORS 허용 필요 (프록시 사용 시 불필요) |

### 오류 응답

모든 오류는 HTTP 상태 코드 + 아래 형식. 프론트는 `detail` 문자열을 그대로 사용자에게 보여줍니다 (한국어 문장으로 작성).

```json
{ "detail": "오류 메시지 (사용자에게 그대로 노출)" }
```

| 상태 | 의미 | 프론트 동작 |
|---|---|---|
| 400 | 입력값 / 비즈니스 규칙 오류 (코인 부족, 중복 닉네임 등) | `detail` 토스트 표시 |
| 401 | 토큰 없음/만료 (`/api/auth/*` 제외) | 토큰 삭제 후 로그인 창 표시 |
| 403 | 관리자 권한 없음 | 안내 표시 |
| 404 | 대상 없음 | `detail` 표시 |
| 422 | 요청 형식 검증 실패 (FastAPI 기본, `detail` 이 배열) | "입력값을 다시 확인해주세요." 표시 |

## User 객체

`GET /api/user/me` 응답이며, 다른 API 응답의 `user` 필드도 같은 형식입니다 (아래 예시에서는 `<User 객체>` 로 줄여 표기).

```json
{
  "id": 1,
  "username": "demo",
  "nickname": "데모학생",
  "avatar_url": "",
  "exp": 0,
  "level": 1,
  "tier_name": "새싹 탐험가 (Lv.1)",
  "tier_level": 1,
  "curr_level_exp": 0,
  "next_level_exp": 100,
  "streak": 0,
  "streak_freezes": 0,
  "streak_lost": 0,
  "total_attendance": 0,
  "coins": 50,
  "consumables": {
    "hint": 3,
    "fifty": 0,
    "booster": 0
  },
  "booster_active": false,
  "inventory": [
    "hat_cap",
    "pet_robot",
    "bg_night"
  ],
  "equipped_items": {
    "hat": "hat_cap",
    "pet": "pet_robot",
    "background": "bg_night"
  },
  "badges": [],
  "title": null,
  "attended_today": false,
  "quest_done": false,
  "quest_claimed": false,
  "solved_count": 0,
  "solved_task_ids": [],
  "vocab_mastered": 0,
  "daily_done_today": false,
  "is_admin": true,
  "skill_level": 0,
  "buddy_color": "",
  "week_attendance": [
    {
      "date": "2026-11-29",
      "attended": false,
      "is_today": false,
      "future": false
    },
    {
      "date": "2026-11-30",
      "attended": false,
      "is_today": false,
      "future": false
    },
    {
      "date": "2026-12-01",
      "attended": false,
      "is_today": false,
      "future": false
    },
    {
      "date": "2026-12-02",
      "attended": false,
      "is_today": false,
      "future": false
    },
    {
      "date": "2026-12-03",
      "attended": false,
      "is_today": false,
      "future": false
    },
    {
      "date": "2026-12-04",
      "attended": false,
      "is_today": false,
      "future": false
    },
    {
      "date": "2026-12-05",
      "attended": false,
      "is_today": true,
      "future": false
    }
  ],
  "placement_done": false,
  "has_interest": true,
  "interest_text": "게임, 축구 경기 기록",
  "created_at": "2026-12-05T19:41:43"
}
```

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | int | 회원 id |
| `username` | string | 아이디 |
| `nickname` | string | 닉네임 |
| `avatar_url` | string | 프로필 이미지 URL, 없으면 "" |
| `exp` | int | 누적 경험치 |
| `level` | int | 레벨 |
| `tier_name` | string | 등급 이름 |
| `tier_level` | int | 등급 단계 |
| `curr_level_exp` | int | 현재 레벨 시작 EXP |
| `next_level_exp` | int | 다음 레벨 EXP |
| `streak` | int | 연속 출석 일수 |
| `streak_freezes` | int | 스트릭 보호권 수 |
| `streak_lost` | int | 끊긴 스트릭 일수 (복구 안내용) |
| `total_attendance` | int | 총 출석일 |
| `coins` | int | 보유 코인 |
| `consumables` | object | 소모품 수량 `{hint, fifty, booster}` |
| `booster_active` | bool | 보상 부스터 켜짐 여부 |
| `inventory` | string[] | 보유 아바타 아이템 id |
| `equipped_items` | object | 장착 아이템 `{hat, glasses, pet, background}` |
| `badges` | string[] | 획득 배지 id |
| `title` | string\|null | 대표 칭호 배지 id |
| `attended_today` | bool | 오늘 출석 여부 |
| `quest_done` | bool | 오늘 퀘스트 모두 완료 |
| `quest_claimed` | bool | 오늘 보상 상자 수령 |
| `solved_count` | int | 통과한 과제 수 |
| `solved_task_ids` | string[] | 통과한 과제 id |
| `vocab_mastered` | int | 외운 단어 수 |
| `daily_done_today` | bool | 오늘 하루 3제 완료 |
| `is_admin` | bool | 관리자 여부. DB `users.role = 'ADMIN'` 이면 true. **true 일 때만** 프로필에 관리자 페이지 버튼이 보이고 `admin.html` 에 들어갈 수 있음 |
| `skill_level` | int | 레벨 테스트 결과 0~3 |
| `buddy_color` | string | 깡냥이 색, 기본 "" |
| `week_attendance` | object[] | 이번 주 7일 출석 `{date, attended, is_today, future}` (일~토) |
| `placement_done` | bool | 레벨 테스트 완료 여부 (false 면 첫 접속 시 테스트 창) |
| `has_interest` | bool | **[신규]** 관심사 유무 (DB `users.has_interest`). false 면 AI 생성 시 랜덤 주제 |
| `interest_text` | string\|null | **[신규]** 관심사 텍스트 (DB `users.interest_text`, 최대 200자). 여러 개면 `", "` 로 구분. 없으면 null |
| `created_at` | string | 가입 일시 |

## 공통 보상 필드

학습/구매 관련 응답(퀴즈 채점, 과제 제출, 하루 3제, 상점, 퀘스트 등)에는 아래 필드가 함께 올 수 있습니다. 프론트는 있으면 토스트·화면 갱신에 사용합니다.

| 필드 | 타입 | 설명 |
|---|---|---|
| `rewards` | object | 이번에 받은 보상 `{exp, coins, hint, ...}` (없으면 `{}`) |
| `new_badges` | object[] | 새로 얻은 배지 `{id, name, emoji, desc, reward}` |
| `user` | User | 갱신된 User 객체 (있으면 프론트 상태를 교체) |
| `attendance` | object | 오늘 첫 학습이라 출석이 인정된 경우만 `{message, rewards, new_badges, streak}` |
| `vocab_added` | object[] | **[신규 v0.3]** 틀려서 개념 단어장에 담긴 개념 `{id, term, is_new, wrong_count}`. 틀리지 않았거나 연결된 개념이 없으면 생략 또는 `[]` (아래 참고) |

### `vocab_added` — 틀린 개념 → 개념 단어장 (v0.3)

채점 API(`POST /api/quiz/check`, `POST /api/daily/answer`, `POST /api/tasks/{task_id}/submit`)에서 **틀렸을 때** 백엔드가 할 일:

1. 그 문제에 연결된 개념을 찾는다 (문제의 개념 태그, 또는 AI 채점 결과의 '새로 틀린 개념' — 중간보고서 3.3 ③).
2. 회원의 개념 단어장에 그 개념이 없으면 새 단어로 추가하고(`is_new: true`), 있으면 틀린 횟수만 +1 한다.
3. 그 단어의 복습 상태를 처음(오늘 복습)으로 되돌린다.
4. 응답에 `vocab_added` 로 알려준다 → 프론트가 "📒 틀린 개념 ○○을(를) 개념 단어장에 담았어요" 알림을 띄우고 단어장을 새로 불러온다.

```json
"vocab_added": [
  { "id": "c_algo_max", "term": "최댓값 찾기", "is_new": true, "wrong_count": 1 }
]
```

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | string | 단어 id (`GET /api/vocab` 의 `words[].id` 와 같아야 함) |
| `term` | string | 단어(개념) 이름 |
| `is_new` | bool | 이번에 단어장에 새로 추가됐으면 true |
| `wrong_count` | int | 지금까지 이 개념을 틀린 횟수 |
| `message` | string | 사용자에게 보여줄 결과 문장 (상점/퀘스트 등) |

## 엔드포인트 요약

| 메서드 | 경로 | 인증 | 설명 |
|---|---|---|---|
| `GET` | `/api/health` | 불필요 | 서버 상태 확인 (헬스 체크) |
| `POST` | `/api/auth/register` | 불필요 | 회원가입 |
| `POST` | `/api/auth/login` | 불필요 | 로그인 |
| `POST` | `/api/auth/logout` | 불필요 | 로그아웃 (헤더의 토큰을 만료 처리) |
| `GET` | `/api/user/me` | 사용자 | 내 정보(User 객체) |
| `POST` | `/api/user/profile` | 사용자 | 닉네임 변경 |
| `POST` | `/api/user/password` | 사용자 | 비밀번호 변경 |
| `POST` | `/api/user/avatar` | 사용자 | 프로필 이미지 업로드 (data URL, base64) |
| `DELETE` | `/api/user/avatar` | 사용자 | 프로필 이미지 삭제 |
| `POST` | `/api/user/buddy` | 사용자 | 기본 캐릭터(깡냥이) 색 변경 |
| `POST` | `/api/user/title` | 사용자 | 대표 칭호 설정 |
| `POST` | `/api/user/equip` | 사용자 | 아바타 아이템 장착 |
| `GET` | `/api/interests/topics` | 사용자 | **[신규]** 관심사 추천 주제 목록 |
| `POST` | `/api/user/interest` | 사용자 | **[신규]** 관심사 저장 / 해제(랜덤 주제) |
| `POST` | `/api/user/attendance` | 사용자 | (안내용) 출석은 학습 활동 시 자동 인정되므로 항상 400 + 안내 메시지 |
| `GET` | `/api/home` | 사용자 | 바탕화면 위젯 / 오늘의 학습 창에 쓰는 메뉴별 진행 현황 |
| `GET` | `/api/room` | 사용자 | 마이룸: User + 오늘의 퀘스트 + 상점 카탈로그(아이템·소모품·묶음·배지) |
| `GET` | `/api/quests` | 사용자 | 오늘의 퀘스트 목록과 진행도 |
| `POST` | `/api/quests/claim` | 사용자 | 퀘스트 보상 상자 열기 (모든 퀘스트 완료 시) |
| `POST` | `/api/shop/buy` | 사용자 | 상점 구매 (아바타 아이템 · 소모품 · 묶음 · `streak_freeze` · `streak_restore`) |
| `POST` | `/api/items/use` | 사용자 | 소모품 사용 (`fifty`: 반반 선택권, `booster`: 보상 부스터) |
| `GET` | `/api/league` | 사용자 | 주간 리그 순위 |
| `POST` | `/api/run` | 사용자 | 파이썬 코드 실행 (샌드박스) |
| `POST` | `/api/quiz/check` | 사용자 | 퀴즈 채점 |
| `POST` | `/api/tasks/{task_id}/submit` | 사용자 | 코드 과제 제출 |
| `POST` | `/api/hints/unlock` | 사용자 | 힌트권으로 과제 힌트 열기 |
| `GET` | `/api/hints/unlocked` | 사용자 | 이미 연 힌트 목록 `{ "task:<과제id>": [1, 2] }` |
| `POST` | `/api/ai/hint` | 사용자 | AI 코치 힌트 (내 코드 + 오류 |
| `POST` | `/api/mentor` | 사용자 | 깡교수님 멘토링 (질문 · 오답 · 과제 실패 · 모르는 단어) |
| `GET` | `/api/wrong-notes` | 사용자 | 오답 노트 목록 (퀴즈 · 과제 · 설계) |
| `POST` | `/api/wrong-notes/{note_id}/memo` | 사용자 | 오답 메모 저장 |
| `GET` | `/api/vocab` | 사용자 | 단어 목록 + 학습 상태 (기본 단어 + 내가 추가한 단어) |
| `GET` | `/api/vocab/lookup` | 사용자 | 입력한 글자와 같은 단어가 이미 있는지 찾기 |
| `POST` | `/api/vocab/custom` | 사용자 | 나만의 단어 추가 |
| `DELETE` | `/api/vocab/custom/{word_id}` | 사용자 | 내가 추가한 단어 삭제 |
| `POST` | `/api/vocab/{word_id}/review` | 사용자 | 외웠어요/몰라요 기록 |
| `GET` | `/api/vocab/{word_id}/quiz` | 사용자 | 단어 퀴즈 1문제 생성 |
| `GET` | `/api/lessons` | 사용자 | 레슨 목록 (요약 + 진행도) |
| `GET` | `/api/lessons/{lesson_id}` | 사용자 | 레슨 상세 (개념 · 퀴즈 · 따라가기/시뮬 · 과제) |
| `GET` | `/api/design` | 사용자 | 설계 시나리오 목록 |
| `GET` | `/api/design/{scenario_id}` | 사용자 | 시나리오 상세 |
| `POST` | `/api/design/{scenario_id}/grade` | 사용자 | 설계 답안 채점 |
| `GET` | `/api/projects` | 사용자 | 프로젝트 목록 + 이어서 할 프로젝트 |
| `POST` | `/api/projects/generate` | 사용자 | **[변경]** AI 맞춤 프로젝트 생성 (주제 = 내 관심사, 없으면 랜덤) |
| `GET` | `/api/projects/{project_id}` | 사용자 | 프로젝트 상세 (의뢰서 · 설계도 · 코드 · 과제) |
| `POST` | `/api/projects/{project_id}/step` | 사용자 | Top-down 단계 완료 기록 |
| `POST` | `/api/projects/{project_id}/explain` | 사용자 | 함수 하나를 내 말로 설명 |
| `GET` | `/api/projects/{project_id}/final` | 사용자 | 내가 통과한 과제 코드를 합친 완성 프로젝트 |
| `GET` | `/api/placement` | 사용자 | 레벨 테스트 문제 |
| `POST` | `/api/placement` | 사용자 | 레벨 테스트 제출 |
| `GET` | `/api/coach/recommend` | 사용자 | 학습 기록 기반 맞춤 추천 |
| `GET` | `/api/speech/topics` | 사용자 | 말로 설명하기 주제 목록 |
| `POST` | `/api/speech/evaluate` | 사용자 | 말로 설명한 내용(음성 인식 텍스트) 평가 |
| `GET` | `/api/daily` | 사용자 | 오늘의 3문제와 진행 상태 |
| `POST` | `/api/daily/answer` | 사용자 | 하루 3제 답안 제출 |
| `GET` | `/api/admin/users` | 관리자 | 회원 목록 |
| `DELETE` | `/api/admin/users/{target_id}` | 관리자 | 회원 삭제 |
| `POST` | `/api/admin/users/{target_id}/admin` | 관리자 | 관리자 권한 부여/해제 |
| `POST` | `/api/admin/users/{target_id}/reset-password` | 관리자 | 비밀번호 초기화 |
| `GET` | `/api/system/status` | 관리자 | DB · AI 서버 연결 상태 (관리자용) |

## 공통

### `GET /api/health`

서버 상태 확인 (헬스 체크)

- 인증: **불필요**

응답 예시 `200`

```json
{
  "ok": true,
  "db": "sqlite",
  "ai": "rule"
}
```

## 1. 인증 (Auth)

### `POST /api/auth/register`

회원가입. 성공 시 바로 로그인 상태(토큰 발급)

- 인증: **불필요**
- 비고: 아이디/닉네임 중복 · 형식 오류 → 400

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `username` | string | Y | 아이디, 최대 20자 (중복 불가) |
| `password` | string | Y | 비밀번호, 최대 128자 |
| `nickname` | string | N | 닉네임, 최대 30자 (비우면 아이디 사용, 중복 불가) |

요청 예시

```json
{
  "username": "demo",
  "password": "example-only",
  "nickname": "데모학생"
}
```

응답 예시 `200`

```json
{
  "token": "demo-token",
  "user": "<User 객체>"
}
```

### `POST /api/auth/login`

로그인. 응답의 `token` 을 이후 요청 헤더 `Authorization: Bearer <token>` 으로 보냄

- 인증: **불필요**
- 비고: 아이디/비밀번호 불일치 → 400

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `username` | string | Y | 아이디 |
| `password` | string | Y | 비밀번호 |

요청 예시

```json
{
  "username": "demo",
  "password": "example-only"
}
```

응답 예시 `200`

```json
{
  "token": "demo-token",
  "user": "<User 객체>",
  "password_initialized": false
}
```

### `POST /api/auth/logout`

로그아웃 (헤더의 토큰을 만료 처리). 토큰이 없거나 만료여도 200

- 인증: **불필요**

응답 예시 `200`

```json
{
  "success": true
}
```

## 2. 사용자 / 프로필

### `GET /api/user/me`

내 정보(User 객체). `/api/user` 도 같은 응답

- 인증: **사용자**
- 비고: 아래 [User 객체](#user-객체) 참고

응답 예시 `200`

```
<User 객체>
```

### `POST /api/user/profile`

닉네임 변경 → User 객체 반환

- 인증: **사용자**
- 비고: 중복 → 400

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `nickname` | string | Y | 최대 30자, 중복 불가 |

요청 예시

```json
{
  "nickname": "데모학생"
}
```

응답 예시 `200`

```
<User 객체>
```

### `POST /api/user/password`

비밀번호 변경

- 인증: **사용자**
- 비고: 현재 비밀번호 불일치 → 400

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `current_password` | string | Y | 현재 비밀번호 |
| `new_password` | string | Y | 새 비밀번호 |

요청 예시

```json
{
  "current_password": "example-only",
  "new_password": "example-only"
}
```

응답 예시 `200`

```json
{
  "success": true
}
```

### `POST /api/user/avatar`

프로필 이미지 업로드 (data URL, base64) → User 객체 (`avatar_url` 갱신)

- 인증: **사용자**
- 비고: 이미지가 아닌 파일 → 400. 프론트는 `avatar_url` 을 `<img src>` 로 그대로 사용

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `image_data` | string | Y | `data:image/png;base64,...` 형식, 최대 800,000자. png/jpeg/gif/webp |

응답 예시: 없음 (형식 확정 필요)

### `DELETE /api/user/avatar`

프로필 이미지 삭제 → User 객체 (`avatar_url: ""`)

- 인증: **사용자**

응답 예시 `200`

```
<User 객체>
```

### `POST /api/user/buddy`

기본 캐릭터(깡냥이) 색 변경 → User 객체

- 인증: **사용자**

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `color` | string | Y | `cheese` `lemon` `peach` `sky` `mint` 중 하나 |

요청 예시

```json
{
  "color": "mint"
}
```

응답 예시 `200`

```
<User 객체>
```

### `POST /api/user/title`

대표 칭호 설정 → User 객체

- 인증: **사용자**

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `title_id` | string | N | 보유 배지 id, 빈 문자열이면 해제 |

요청 예시

```json
{
  "title_id": ""
}
```

응답 예시 `200`

```
<User 객체>
```

### `POST /api/user/equip`

아바타 아이템 장착 → User 객체

- 인증: **사용자**

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `category` | string | Y | `hat` `glasses` `pet` `background` |
| `item_id` | string | Y | 보유한 아이템 id |

요청 예시

```json
{
  "category": "hat",
  "item_id": "hat_cap"
}
```

응답 예시 `200`

```
<User 객체>
```

### `GET /api/interests/topics` **[신규]**

관심사 고르기 화면의 추천 주제 목록. 관심사가 없는 회원의 AI 생성 시 랜덤 주제 풀로도 사용 (중간보고서 3.3).

- 인증: **사용자**
- 비고: 주제 아이콘(이모지)은 프론트에서 붙이므로 문자열만 내려주면 됨. 관리자가 관리할 수 있도록 DB 테이블 보관 권장

응답 예시 `200`

```json
{
  "topics": ["게임", "지하철 길찾기", "음악 플레이리스트", "가계부", "날씨 알림", "도서관 대출 관리", "식당 웨이팅 줄",
             "영화 추천", "운동 기록", "쇼핑몰 장바구니", "메신저 채팅", "학점 계산기", "택배 배송 추적", "일정 관리", "주식 차트"]
}
```

### `POST /api/user/interest` **[신규]**

관심사 저장 → User 객체 반환 (`has_interest`, `interest_text` 갱신). 회원가입 직후(레벨 테스트 전), 프로필, 가상 프로젝트 화면에서 호출.

- 인증: **사용자**
- 비고: `interest_text` 가 `null` 또는 빈 문자열이면 관심사 해제 → `has_interest=false`, `interest_text=null` (AI가 랜덤 주제 사용). 200자 초과 → 400

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `interest_text` | string\|null | Y | 관심사 텍스트, 최대 200자. 프론트는 최대 3개(각 20자)를 `", "` 로 이어서 보냄 |

요청 예시

```json
{ "interest_text": "게임, 축구 경기 기록" }
```

```json
{ "interest_text": null }
```

응답 예시 `200`

```
<User 객체>
```

### `POST /api/user/attendance`

(안내용) 출석은 학습 활동 시 자동 인정되므로 항상 400 + 안내 메시지

- 인증: **사용자**
- 비고: 출석 인정은 학습 API 응답의 `attendance` 필드로 전달 ([공통 보상 필드](#공통-보상-필드) 참고)

응답 예시 `400`

```json
{
  "detail": "오늘은 이미 출석했어요! 내일 또 만나요."
}
```

## 3. 홈 · 마이룸 · 퀘스트 · 상점

### `GET /api/home`

바탕화면 위젯 / 오늘의 학습 창에 쓰는 메뉴별 진행 현황

- 인증: **사용자**

응답 예시 `200`

```json
{
  "vocab": {
    "total": 41,
    "mastered": 0,
    "due": 41
  },
  "algo": {
    "total": 6,
    "cleared": 0
  },
  "ds": {
    "total": 5,
    "cleared": 0
  },
  "design": {
    "total": 4,
    "passed": 0
  },
  "projects": {
    "total": 4,
    "completed": 0,
    "in_progress": [],
    "current": null
  },
  "daily": {
    "total": 3,
    "answered": 0,
    "correct": 0,
    "completed": false
  },
  "quiz_cleared": 0
}
```

### `GET /api/room`

마이룸: User + 오늘의 퀘스트 + 상점 카탈로그(아이템·소모품·묶음·배지)

- 인증: **사용자**

응답 예시 `200`

```json
{
  "user": "<User 객체>",
  "quests": {
    "date": "2026-12-05",
    "quests": [
      {
        "id": "attend",
        "title": "출석체크 하기",
        "progress": 0,
        "target": 1,
        "done": false
      },
      {
        "id": "daily",
        "title": "하루 3제 완주하기",
        "progress": 0,
        "target": 1,
        "done": false
      },
      "... 외 1개"
    ],
    "all_done": false,
    "claimed": false,
    "chest_reward": {
      "exp": 20,
      "coins": 30,
      "hint": 2
    }
  },
  "catalog": {
    "items": {
      "hat_cap": {
        "name": "코더 캡",
        "category": "hat",
        "emoji": "🧢",
        "price": 0,
        "rarity": "common"
      },
      "hat_ribbon": {
        "name": "리본 머리띠",
        "category": "hat",
        "emoji": "🎀",
        "price": 60,
        "rarity": "common"
      },
      "hat_grad": {
        "name": "학사모",
        "category": "hat",
        "emoji": "🎓",
        "price": 120,
        "rarity": "rare"
      },
      "hat_tophat": {
        "name": "마법사 모자",
        "category": "hat",
        "emoji": "🎩",
        "price": 150,
        "rarity": "rare"
      },
      "hat_crown": {
        "name": "파이썬 마스터 왕관",
        "category": "hat",
        "emoji": "👑",
        "price": 300,
        "rarity": "epic"
      },
      "glasses_round": {
        "name": "동그란 안경",
        "category": "glasses",
        "emoji": "👓",
        "price": 60,
        "rarity": "common"
      },
      "glasses_sun": {
        "name": "선글라스",
        "category": "glasses",
        "emoji": "🕶️",
        "price": 120,
        "rarity": "rare"
      },
      "glasses_lab": {
        "name": "실험실 고글",
        "category": "glasses",
        "emoji": "🥽",
        "price": 160,
        "rarity": "rare"
      },
      "pet_robot": {
        "name": "씨봇",
        "category": "pet",
        "emoji": "🤖",
        "price": 0,
        "rarity": "common"
      },
      "pet_cat": {
        "name": "코딩 고양이",
        "category": "pet",
        "emoji": "🐱",
        "price": 100,
        "rarity": "common"
      },
      "pet_duck": {
        "name": "러버덕 (디버깅 친구)",
        "category": "pet",
        "emoji": "🦆",
        "price": 150,
        "rarity": "rare"
      },
      "pet_owl": {
        "name": "밤샘 부엉이",
        "category": "pet",
        "emoji": "🦉",
        "price": 180,
        "rarity": "rare"
      },
      "pet_snake": {
        "name": "버그 잡는 뱀",
        "category": "pet",
        "emoji": "🐍",
        "price": 260,
        "rarity": "epic"
      },
      "bg_night": {
        "name": "밤하늘",
        "category": "background",
        "emoji": "🌌",
        "price": 0,
        "rarity": "common"
      },
      "bg_forest": {
        "name": "초록 숲",
        "category": "background",
        "emoji": "🌲",
        "price": 80,
        "rarity": "common"
      },
      "bg_ocean": {
        "name": "푸른 바다",
        "category": "background",
        "emoji": "🌊",
        "price": 100,
        "rarity": "common"
      },
      "bg_sunset": {
        "name": "노을",
        "category": "background",
        "emoji": "🌇",
        "price": 140,
        "rarity": "rare"
      },
      "bg_galaxy": {
        "name": "은하수",
        "category": "background",
        "emoji": "✨",
        "price": 250,
        "rarity": "epic"
      }
    },
    "consumables": {
      "hint": {
        "name": "힌트권",
        "emoji": "💡",
        "price": 30,
        "desc": "코드 과제의 단계별 힌트 1개를 열어요. 한 번 연 힌트는 다시 볼 때 무료예요."
      },
      "fifty": {
        "name": "반반 선택권",
        "emoji": "✂️",
        "price": 25,
        "desc": "하루 3제·퀴즈에서 틀린 선택지 2개를 지워요"
      },
      "booster": {
        "name": "보상 부스터",
        "emoji": "🚀",
        "price": 40,
        "desc": "켜두면 다음 코드 과제 첫 통과 보상이 2배!"
      }
    },
    "bundles": {
      "hint_pack3": {
        "name": "힌트권 3장 묶음",
        "emoji": "💡",
        "price": 80,
        "gives": {
          "hint": 3
        },
        "desc": "힌트권 3장을 10코인 싸게!"
      }
    },
    "badges": {
      "first_task": {
        "name": "첫 과제 통과",
        "emoji": "🎯",
        "desc": "코드 과제를 처음으로 통과했어요"
      },
      "self_solver": {
        "name": "자력 해결사",
        "emoji": "🧠",
        "desc": "힌트 없이 코드 과제 5개 통과"
      },
      "daily_7": {
        "name": "출근길 코더",
        "emoji": "🚇",
        "desc": "하루 3제를 7번 완주"
      },
      "vocab_20": {
        "name": "단어장 마스터",
        "emoji": "📇",
        "desc": "개념 단어 20개 외우기"
      },
      "algo_all": {
        "name": "알고리즘 탐험가",
        "emoji": "🧭",
        "desc": "알고리즘 모드의 모든 과제 통과"
      },
      "ds_all": {
        "name": "자료구조 건축가",
        "emoji": "🧱",
        "desc": "자료구조 모드의 모든 과제 통과"
      },
      "designer_3": {
        "name": "꼼꼼한 설계자",
        "emoji": "📐",
        "desc": "설계 시뮬레이션 3개 합격"
      },
      "project_1": {
        "name": "첫 프로젝트 완성",
        "emoji": "🚀",
        "desc": "가상 프로젝트 하나의 과제를 모두 통과"
      },
      "project_3": {
        "name": "프로젝트 메이커",
        "emoji": "🏆",
        "desc": "가상 프로젝트 3개 완성"
      },
      "streak_3": {
        "name": "3일 불꽃",
        "emoji": "🔥",
        "desc": "3일 연속 출석"
      },
      "streak_7": {
        "name": "일주일 개근",
        "emoji": "📅",
        "desc": "7일 연속 출석"
      },
      "quest_clear": {
        "name": "퀘스트 완료",
        "emoji": "📜",
        "desc": "일일 퀘스트 보상 상자 첫 개봉"
      },
      "collector_8": {
        "name": "수집가",
        "emoji": "🎒",
        "desc": "아바타 아이템 8개 보유"
      },
      "comeback": {
        "name": "오답 극복",
        "emoji": "💪",
        "desc": "오답 노트 문제를 다시 풀어 해결"
      }
    },
    "badge_reward": {
      "coins": 30,
      "hint": 1
    },
    "streak_freeze": {
      "price": 50,
      "max": 2
    },
    "streak_restore": {
      "price": 120
    }
  }
}
```

### `GET /api/quests`

오늘의 퀘스트 목록과 진행도

- 인증: **사용자**

응답 예시 `200`

```json
{
  "date": "2026-12-05",
  "quests": [
    {
      "id": "attend",
      "title": "출석체크 하기",
      "progress": 0,
      "target": 1,
      "done": false
    },
    {
      "id": "daily",
      "title": "하루 3제 완주하기",
      "progress": 0,
      "target": 1,
      "done": false
    },
    "... 외 1개"
  ],
  "all_done": false,
  "claimed": false,
  "chest_reward": {
    "exp": 20,
    "coins": 30,
    "hint": 2
  }
}
```

### `POST /api/quests/claim`

퀘스트 보상 상자 열기 (모든 퀘스트 완료 시)

- 인증: **사용자**
- 비고: 미완료 / 이미 수령 → 400. 응답은 [보상 응답](#공통-보상-필드) 형식

응답 예시 `400`

```json
{
  "detail": "오늘의 퀘스트를 모두 완료해야 상자를 열 수 있어요."
}
```

### `POST /api/shop/buy`

상점 구매 (아바타 아이템 · 소모품 · 묶음 · `streak_freeze` · `streak_restore`)

- 인증: **사용자**
- 비고: 코인 부족 / 없는 아이템 → 400

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `item_id` | string | Y | 카탈로그의 id |

요청 예시

```json
{
  "item_id": "fifty"
}
```

응답 예시 `200`

```json
{
  "success": true,
  "message": "✂️ [반반 선택권] 구매 완료!",
  "rewards": {},
  "new_badges": [],
  "user": "<User 객체>"
}
```

### `POST /api/items/use`

소모품 사용 (`fifty`: 반반 선택권, `booster`: 보상 부스터)

- 인증: **사용자**
- 비고: 보유 수량 없음 → 400

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `item` | string | Y | `fifty` \| `booster` |
| `stage_id` | string\|null | N | 반반 선택권: 퀴즈 ref 또는 `daily:<번호>` |

요청 예시

```json
{
  "item": "fifty",
  "stage_id": "lesson:algo_max:0"
}
```

응답 예시 `200`

```json
{
  "success": true,
  "item": "fifty",
  "user": "<User 객체>",
  "removed_options": [
    0,
    2
  ]
}
```

### `GET /api/league`

주간 리그 순위

- 인증: **사용자**

응답 예시 `200`

```json
{
  "week_start": "2026-11-30",
  "ranking": [],
  "me": null
}
```

## 4. 코드 실행 · 퀴즈 · 과제 · 힌트

### `POST /api/run`

파이썬 코드 실행 (샌드박스). 오류면 초보자용 설명 포함

- 인증: **사용자**
- 비고: `error_stage`: 성공이면 `null`, 실패면 `syntax` / `runtime` 등 단계 이름. `input()` 은 지원 안 함

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `code` | string | Y | 파이썬 코드 |

요청 예시

```json
{
  "code": "print('안녕, 코드깡!')"
}
```

응답 예시 `200`

```json
{
  "success": true,
  "error_stage": null,
  "output": "안녕, 코드깡!\n"
}
```

요청 예시

```json
{
  "code": "x = 3\nif x > 1\n    print(x)"
}
```

응답 예시 `200`

```json
{
  "success": false,
  "error_stage": "syntax",
  "line": 2,
  "concept": "콜론(:) 누락",
  "message": "2번째 줄 끝에 콜론(:)이 빠졌어요. if / for / while / def 줄은 항상 ':'로 끝나요.",
  "raw_error": "File \"main.py\", line 2\n    if x > 1\n            ^\nSyntaxError: expected ':'",
  "output": ""
}
```

### `POST /api/quiz/check`

퀴즈 채점. 틀리면 오답노트에 자동 저장

- 인증: **사용자**
- 비고: 응답에 [공통 보상 필드](#공통-보상-필드) 포함
- **[변경 v0.3]** 틀리면 그 개념을 개념 단어장에 추가하고 응답에 `vocab_added` 를 넣어 주세요 → [vocab_added](#vocab_added--틀린-개념--개념-단어장-v03)

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `ref` | string | Y | 퀴즈 참조 id (예: `lesson:algo_max:0`) |
| `choice` | int | Y | 선택한 보기 index (0~9) |

요청 예시

```json
{
  "ref": "lesson:algo_max:0",
  "choice": 0
}
```

응답 예시 `200`

```json
{
  "correct": false,
  "answer": 1,
  "explain": "모든 값을 한 번씩 보므로 데이터 수에 비례해요. 그래서 시간 복잡도는 O(n)이에요.",
  "first_clear": false,
  "rewards": {},
  "new_badges": [],
  "user": "<User 객체>",
  "attendance": {
    "message": "📚 오늘 학습으로 출석 인정! 1일 연속 학습 중이에요.",
    "rewards": {
      "exp": 25,
      "coins": 20,
      "hint": 1
    },
    "new_badges": [],
    "streak": 1
  }
}
```

### `POST /api/tasks/{task_id}/submit`

코드 과제 제출 → 테스트 케이스 채점

- 인증: **사용자**
- 비고: 실패 시 오답노트 자동 저장
- **[변경 v0.3]** 틀리면 그 개념을 개념 단어장에 추가하고 응답에 `vocab_added` 를 넣어 주세요 → [vocab_added](#vocab_added--틀린-개념--개념-단어장-v03)

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `task_id` | path | 과제 id (예: `t_algo_min`) |

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `code` | string | Y | 제출 코드 |

요청 예시

```json
{
  "code": "def find_min(nums):\n    # 여기에 코드를 작성하세요\n    pass\n"
}
```

응답 예시 `200`

```json
{
  "passed": false,
  "message": "테스트 4개 중 0개를 통과했어요. 틀린 테스트의 기대값과 내 결과를 비교해보세요.",
  "results": [
    {
      "call": "find_min([3, 7, 2, 9, 4])",
      "expected": "2",
      "got": "None",
      "ok": false,
      "hidden": false
    },
    {
      "call": "find_min([5])",
      "expected": "5",
      "got": "None",
      "ok": false,
      "hidden": false
    },
    "... 외 2개"
  ],
  "passed_count": 0,
  "total": 4,
  "output": "",
  "line": null,
  "concept": null,
  "first_clear": false,
  "rewards": {},
  "boosted": false,
  "project_completed": false,
  "project_rewards": {},
  "new_badges": [],
  "user": "<User 객체>"
}
```

### `POST /api/hints/unlock`

힌트권으로 과제 힌트 열기

- 인증: **사용자**
- 비고: 힌트권 부족 → 400

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `scope` | string | Y | `task` |
| `target_id` | string | Y | 과제 id |
| `level` | int | Y | 1 또는 2 |

요청 예시

```json
{
  "scope": "task",
  "target_id": "t_algo_min",
  "level": 1
}
```

응답 예시 `200`

```json
{
  "hint": {
    "level": 1,
    "title": "1단계 힌트: 방향 잡기",
    "message": "best = nums[0] 으로 시작해서 for x in nums: 로 하나씩 비교해보세요. 최댓값과 비교 방향만 반대예요."
  },
  "newly_unlocked": true,
  "user": "<User 객체>"
}
```

### `GET /api/hints/unlocked`

이미 연 힌트 목록 `{ "task:<과제id>": [1, 2] }`

- 인증: **사용자**

응답 예시 `200`

```json
{}
```

### `POST /api/ai/hint`

AI 코치 힌트 (내 코드 + 오류 → 다음 한 걸음)

- 인증: **사용자**

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `task_id` | string | Y | 과제 id |
| `code` | string | N | 현재 코드 |
| `error` | string | N | 오류 메시지 |
| `level` | int | N | 1~3, 기본 1 |

요청 예시

```json
{
  "task_id": "t_algo_min",
  "code": "",
  "error": "",
  "level": 1
}
```

응답 예시 `200`

```json
{
  "hint": "best = nums[0] 으로 시작해서 for x in nums: 로 하나씩 비교해보세요. 최댓값과 비교 방향만 반대예요.",
  "concept": "",
  "line": null,
  "level": 1,
  "engine": "rule"
}
```

### `POST /api/mentor`

깡교수님 멘토링 (질문 · 오답 · 과제 실패 · 모르는 단어)

- 인증: **사용자**

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `event` | string | N | `ask` `quiz_wrong` `task_fail` `vocab_unknown` `pane` (기본 `ask`) |
| `pane` | string | N | 현재 화면 이름 |
| `question` | string | N | 질문 |
| `ref` | string | N | 퀴즈 ref |
| `choice` | int\|null | N | 고른 보기 |
| `task_id` | string | N | 과제 id |
| `code` | string | N | 코드 |
| `error` | string | N | 오류 |
| `concept` | string | N | 개념 |
| `word_id` | string | N | 단어 id |

요청 예시

```json
{
  "event": "ask",
  "pane": "home",
  "question": "리스트가 뭐야?"
}
```

응답 예시 `200`

```json
{
  "message": "'리스트 (배열)': 번호(인덱스)가 붙은 칸에 순서대로 담는 가장 기본 그릇. 기차 칸처럼 순서가 있는 모음이에요.",
  "tips": [],
  "question": "이 설명을 내 말로 한 문장으로 바꿔 말해볼까요?",
  "actions": [
    {
      "label": "📘 '리스트 (배열)' 레슨 보기",
      "open": {
        "kind": "lesson",
        "id": "ds_list",
        "step": "concept"
      }
    }
  ],
  "concept": "리스트 (배열)",
  "engine": "rule"
}
```

## 5. 오답 노트

### `GET /api/wrong-notes`

오답 노트 목록 (퀴즈 · 과제 · 설계)

- 인증: **사용자**

응답 예시 `200`

```json
[
  {
    "id": 2,
    "user_id": 1,
    "problem_id": "task:t_algo_min",
    "problem_title": "최솟값 찾기 함수 만들기",
    "concept_tag": "코드 과제",
    "failed_code": "def find_min(nums):\n    # 여기에 코드를 작성하세요\n    pass\n",
    "error_line": null,
    "error_concept": "테스트 실패",
    "memo": "",
    "is_resolved": 0,
    "attempt_count": 1,
    "created_at": "2026-12-05T19:41:43",
    "updated_at": "2026-12-05T19:41:43",
    "explain": null,
    "detail": {
      "kind": "task",
      "message": "테스트 4개 중 0개를 통과했어요. 틀린 테스트의 기대값과 내 결과를 비교해보세요.",
      "concept": "",
      "line": null,
      "task_desc": "숫자 리스트 nums를 받아 **가장 작은 값**을 돌려주는 함수 `find_min(nums)`를 만드세요.\n내장 함수 min()은 쓰지 말고, 위의 '기억하면서 훑기' 방식으로 직접 구현해보세요.",
      "failed": [
        {
          "call": "find_min([3, 7, 2, 9, 4])",
          "expected": "2",
          "got": "None"
        },
        {
          "call": "find_min([5])",
          "expected": "5",
          "got": "None"
        }
      ],
      "hidden_failed": 2,
      "why": "결과가 None이에요. 함수 끝에서 값을 return 하지 않았거나, print만 하고 돌려주지 않았을 가능성이 커요."
    },
    "kind": "task",
    "open": {
      "kind": "lesson",
      "id": "algo_max",
      "task": "t_algo_min"
    }
  },
  {
    "id": 1,
    "user_id": 1,
    "problem_id": "quiz:lesson:algo_max:0",
    "problem_title": "알고리즘 · 최댓값 찾기",
    "concept_tag": "최댓값 찾기",
    "failed_code": "Q. 리스트에 값이 n개 있을 때 최댓값 찾기에서 비교는 대략 몇 번 할까요?\n\n내 답: 1번\n정답: n번 정도\n\n해설: 모든 값을 한 번씩 보므로 데이터 수에 비례해요. 그래서 시간 복잡도는 O(n)이에요.",
    "error_line": null,
    "error_concept": "개념 퀴즈",
    "memo": "",
    "is_resolved": 1,
    "attempt_count": 1,
    "created_at": "2026-12-05T19:41:43",
    "updated_at": "2026-12-05T19:41:43",
    "explain": null,
    "detail": {
      "kind": "quiz",
      "question": "리스트에 값이 n개 있을 때 최댓값 찾기에서 비교는 대략 몇 번 할까요?",
      "code": "",
      "picked": "1번",
      "answer": "n번 정도",
      "why": "모든 값을 한 번씩 보므로 데이터 수에 비례해요. 그래서 시간 복잡도는 O(n)이에요.",
      "wrong_why": "'1번'은(는) 이 문제의 조건과 맞지 않아요. 정답 'n번 정도'과(와) 비교하며 아래 해설을 읽어보세요."
    },
    "kind": "quiz",
    "open": {
      "kind": "lesson",
      "id": "algo_max"
    }
  }
]
```

### `POST /api/wrong-notes/{note_id}/memo`

오답 메모 저장

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `note_id` | path | 오답 id (int) |

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `memo` | string | Y | 최대 2000자 |

요청 예시

```json
{
  "memo": "다음엔 인덱스 확인하기"
}
```

응답 예시 `200`

```json
{
  "success": true
}
```

## 6. 개념 단어장

### `GET /api/vocab`

단어 목록 + 학습 상태 (기본 단어 + 내가 추가한 단어 + **틀려서 자동으로 담긴 개념**)

- 인증: **사용자**
- **[변경 v0.3]** 틀린 적이 있는 단어에는 `wrong` 필드를 넣어 주세요. 프론트는 `wrong` 이 있는 단어를 **❗ 틀린 개념** 목록(최근 틀린 순)으로 따로 보여줍니다. 틀린 적 없으면 `wrong` 생략 또는 `null`.

| `words[].wrong` 필드 | 타입 | 설명 |
|---|---|---|
| `count` | int | 틀린 횟수 |
| `last_at` | string | 마지막으로 틀린 일시 `YYYY-MM-DDTHH:MM:SS` (정렬용) |
| `sources` | string[] | 어디서 틀렸는지 (예: `"하루 3제"`, `"알고리즘·자료구조 퀴즈"`, `"코드 과제"`) |

틀린 개념 단어 예시

```json
{
  "id": "c_algo_max",
  "term": "최댓값 찾기",
  "cat": "concept",
  "meaning": "모든 값을 한 번씩 보면서 '지금까지 가장 큰 값'을 기억하는 가장 기본적인 알고리즘",
  "concept": "",
  "example": "",
  "output": "",
  "progress": null,
  "wrong": { "count": 2, "last_at": "2026-12-05T10:33:12", "sources": ["하루 3제", "알고리즘·자료구조 퀴즈"] }
}
```

응답 예시 `200`

```json
{
  "categories": {
    "mine": "⭐ 내 단어",
    "basic": "기본 함수",
    "control": "흐름 제어",
    "list": "리스트",
    "string": "문자열",
    "dict": "딕셔너리·집합",
    "concept": "설계 개념"
  },
  "words": [
    {
      "id": "print",
      "term": "print()",
      "cat": "basic",
      "meaning": "값을 화면에 출력한다",
      "concept": "프로그램이 지금 무엇을 하고 있는지 눈으로 확인하는 가장 기본 도구예요. 여러 값을 쉼표로 넘기면 띄어쓰기로 이어서 출력해요.",
      "example": "print(\"점수:\", 90)",
      "output": "점수: 90",
      "progress": null
    },
    {
      "id": "len",
      "term": "len()",
      "cat": "basic",
      "meaning": "길이(원소 개수)를 센다",
      "concept": "리스트·문자열·딕셔너리 등 '모음'의 크기를 알려줘요. 반복 횟수나 마지막 인덱스(len-1)를 정할 때 자주 써요.",
      "example": "print(len([3, 1, 4]))",
      "output": "3",
      "progress": null
    },
    "... 외 39개"
  ],
  "mastered_box": 3,
  "today": "2026-12-05"
}
```

### `GET /api/vocab/lookup`

입력한 글자와 같은 단어가 이미 있는지 찾기

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `q` | query | 검색어 |

응답 예시 `200`

```json
{
  "match": null
}
```

### `POST /api/vocab/custom`

나만의 단어 추가

- 인증: **사용자**

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `term` | string | Y | 최대 40자 |
| `meaning` | string | Y | 최대 200자 |
| `note` | string | N | 최대 500자 |
| `source` | string | N | 출처, 최대 80자 |

요청 예시

```json
{
  "term": "변수",
  "meaning": "값을 담는 상자",
  "note": "",
  "source": ""
}
```

응답 예시 `200`

```json
{
  "word": {
    "id": "u1",
    "term": "변수",
    "meaning": "값을 담는 상자",
    "note": "",
    "source": ""
  }
}
```

### `DELETE /api/vocab/custom/{word_id}`

내가 추가한 단어 삭제

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `word_id` | path | 단어 id (예: `u1`) |

응답 예시 `200`

```json
{
  "success": true
}
```

### `POST /api/vocab/{word_id}/review`

외웠어요/몰라요 기록

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `word_id` | path | 단어 id |

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `known` | bool | Y | 외웠으면 true |

요청 예시

```json
{
  "known": true
}
```

응답 예시 `200`

```json
{
  "success": true,
  "message": "",
  "rewards": {},
  "new_badges": [],
  "user": "<User 객체>",
  "word_id": "print",
  "box": 2,
  "next_review": "2026-12-06",
  "first_mastered": false
}
```

### `GET /api/vocab/{word_id}/quiz`

단어 퀴즈 1문제 생성

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `word_id` | path | 단어 id |

응답 예시 `200`

```json
{
  "ref": "vocab:print",
  "question": "다음 뜻에 맞는 것은? — \"값을 화면에 출력한다\"",
  "options": [
    "print()",
    "len()",
    "... 외 2개"
  ],
  "title": "단어장 · print()",
  "code": ""
}
```

## 7. 알고리즘 / 자료구조 레슨

### `GET /api/lessons`

레슨 목록 (요약 + 진행도)

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `mode` | query | `algo`(기본) \| `ds` |

응답 예시 `200`

```json
[
  {
    "id": "algo_max",
    "mode": "algo",
    "title": "최댓값 찾기",
    "emoji": "🏔️",
    "level": 1,
    "summary": "모든 값을 한 번씩 보면서 '지금까지 가장 큰 값'을 기억하는 가장 기본적인 알고리즘",
    "complexity": "O(n)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
  },
  {
    "id": "algo_linear",
    "mode": "algo",
    "title": "선형 탐색",
    "emoji": "🔦",
    "level": 1,
    "summary": "원하는 값을 찾을 때까지 앞에서부터 하나씩 확인하는 탐색",
    "complexity": "O(n)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
  },
  "... 외 4개"
]
```

### `GET /api/lessons/{lesson_id}`

레슨 상세 (개념 · 퀴즈 · 따라가기/시뮬 · 과제)

- 인증: **사용자**
- 비고: 없는 id → 404

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `lesson_id` | path | 예: `algo_max`, `ds_stack` |

응답 예시 `200`

```json
{
  "id": "algo_max",
  "mode": "algo",
  "title": "최댓값 찾기",
  "emoji": "🏔️",
  "level": 1,
  "summary": "모든 값을 한 번씩 보면서 '지금까지 가장 큰 값'을 기억하는 가장 기본적인 알고리즘",
  "concept": "데이터를 **처음부터 끝까지 한 번** 훑으면서, 지금까지 본 것 중 가장 큰 값을 `best`라는 변수에 기억해요. 새 값이 `best`보다 크면 바꿔치기! 이 '기억하면서 훑기' 패턴은 합계·개수 세기·최솟값 등…",
  "real_life": "줄 선 친구들 중 가장 키 큰 사람 찾기: 첫 사람을 기억해두고, 한 명씩 비교하며 더 크면 기억을 바꿔요.",
  "flow": [
    "시작",
    "첫 번째 값을 best에 저장",
    "... 외 4개"
  ],
  "code": "def find_max(nums):\n    best = nums[0]          # 1) 첫 값을 기억\n    for x in nums[1:]:      # 2) 나머지를 하나씩\n        if x > be…",
  "complexity": "O(n)",
  "trace": {
    "kind": "array",
    "frames": [
      {
        "arr": [
          3,
          7,
          "... 외 3개"
        ],
        "hl": [
          0
        ],
        "ok": [],
        "note": "best = 3 (첫 값으로 시작)"
      },
      {
        "arr": [
          3,
          7,
          "... 외 3개"
        ],
        "hl": [
          1
        ],
        "ok": [],
        "note": "7 > 3 → best = 7"
      },
      "... 외 3개"
    ]
  },
  "sim": null,
  "quiz": [
    {
      "ref": "lesson:algo_max:0",
      "question": "리스트에 값이 n개 있을 때 최댓값 찾기에서 비교는 대략 몇 번 할까요?",
      "options": [
        "1번",
        "n번 정도",
        "... 외 2개"
      ],
      "cleared": false
    },
    {
      "ref": "lesson:algo_max:1",
      "question": "best를 0으로 시작하면 어떤 입력에서 틀린 답이 나올까요?",
      "options": [
        "[1, 2, 3]",
        "[5]",
        "... 외 2개"
      ],
      "cleared": false
    }
  ],
  "task": {
    "id": "t_algo_min",
    "title": "최솟값 찾기 함수 만들기",
    "desc": "숫자 리스트 nums를 받아 **가장 작은 값**을 돌려주는 함수 `find_min(nums)`를 만드세요.\n내장 함수 min()은 쓰지 말고, 위의 '기억하면서 훑기' 방식으로 직접 구현해보세요.",
    "starter": "def find_min(nums):\n    # 여기에 코드를 작성하세요\n    pass\n",
    "exp": 20,
    "examples": [
      {
        "call": "find_min([3, 7, 2, 9, 4])",
        "expected": "2"
      },
      {
        "call": "find_min([5])",
        "expected": "5"
      }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [
      "쓰지 않기: min()"
    ],
    "cleared": false
  }
}
```

## 8. 설계 시뮬레이터

### `GET /api/design`

설계 시나리오 목록

- 인증: **사용자**

응답 예시 `200`

```json
[
  {
    "id": "design_library",
    "title": "동네 도서관 대출 시스템",
    "emoji": "📚",
    "level": 1,
    "brief": "작은 동네 도서관에서 종이 대출 장부를 프로그램으로 바꾸고 싶어해요. 사서 선생님의 요청을 읽고 어떤 그릇(자료구조)에 무엇을 담을지, 대출 처리는 어떤 순서로 할지 설계해보세요.",
    "passed": false
  },
  {
    "id": "design_cafe",
    "title": "카페 주문 키오스크",
    "emoji": "☕",
    "level": 1,
    "brief": "동네 카페 사장님이 키오스크 프로그램을 의뢰했어요. 메뉴판, 장바구니, 주문 대기열을 어떻게 담을지와 주문 흐름을 설계해보세요.",
    "passed": false
  },
  "... 외 2개"
]
```

### `GET /api/design/{scenario_id}`

시나리오 상세

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `scenario_id` | path | 예: `design_library` |

응답 예시 `200`

```json
{
  "id": "design_library",
  "title": "동네 도서관 대출 시스템",
  "emoji": "📚",
  "level": 1,
  "brief": "작은 동네 도서관에서 종이 대출 장부를 프로그램으로 바꾸고 싶어해요. 사서 선생님의 요청을 읽고 어떤 그릇(자료구조)에 무엇을 담을지, 대출 처리는 어떤 순서로 할지 설계해보세요.",
  "requirements": [
    "책 제목을 말하면 지금 빌릴 수 있는지 바로 알려줘야 해요.",
    "인기 책은 예약을 받고, 먼저 예약한 사람에게 먼저 빌려줘요.",
    "... 외 1개"
  ],
  "decisions": [
    {
      "question": "요구사항 1: '책 제목 → 대출 상태'를 바로 찾으려면 어떤 자료구조가 알맞을까요?",
      "options": [
        "리스트",
        "딕셔너리",
        "... 외 2개"
      ]
    },
    {
      "question": "요구사항 2: 예약자 명단은 어떤 자료구조로 관리할까요?",
      "options": [
        "큐",
        "스택",
        "... 외 2개"
      ]
    },
    "... 외 2개"
  ],
  "flow": {
    "title": "책 한 권 대출 처리 흐름",
    "blocks": [
      {
        "id": "b",
        "kind": "io",
        "text": "빌릴 책 제목을 입력받는다"
      },
      {
        "id": "f",
        "kind": "end",
        "text": "끝"
      },
      "... 외 4개"
    ]
  },
  "passed": false
}
```

### `POST /api/design/{scenario_id}/grade`

설계 답안 채점

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `scenario_id` | path | 시나리오 id |

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `choices` | int[] | Y | 단계별 선택 index (최대 20개) |
| `flow` | string[] | Y | 흐름 순서 (최대 20개) |

요청 예시

```json
{
  "choices": [
    0,
    0,
    0
  ],
  "flow": []
}
```

응답 예시 `200`

```json
{
  "decisions": [
    {
      "ok": false,
      "picked": 0,
      "answer": 1,
      "explain": "제목(키)으로 상태(값)를 바로 찾아야 하므로 딕셔너리가 알맞아요. 책이 수만 권이어도 평균 O(1)로 찾아요.",
      "concept": {
        "name": "딕셔너리 (키 → 값)",
        "text": "이름표(키)를 붙여 값을 넣고, 이름표로 바로 꺼내는 그릇이에요. '○○로 찾는다'는 요구가 보이면 딕셔너리를 먼저 떠올리세요. 몇 만 개여도 평균 O(1)로 찾아요.",
        "signal": "'~로 찾는다', '~을 누르면 ~가 나온다'",
        "open": {
          "kind": "lesson",
          "id": "ds_dict"
        }
      },
      "wrong_why": "내가 고른 '리스트': 리스트는 순서대로 담고 번호로 읽는 그릇이에요. 이름으로 찾거나 '이미 있나?'를 확인하려면 처음부터 하나씩 훑어야 해서 데이터가 많을수록 느려요. 이 요구사항에는 '딕셔너리'이(가) 더 알맞…"
    },
    {
      "ok": true,
      "picked": 0,
      "answer": 0,
      "explain": "먼저 예약한 사람이 먼저 빌리는 FIFO 규칙이므로 큐가 딱 맞아요.",
      "concept": null
    },
    "... 외 2개"
  ],
  "flow_ok": false,
  "flow_position_ok": [
    false,
    false,
    "... 외 4개"
  ],
  "correct_flow": [
    "a",
    "b",
    "... 외 4개"
  ],
  "flow_concept": {
    "name": "흐름도 읽는 법",
    "text": "흐름도는 '시작 → 입력 → 판단/처리 → 출력 → 끝' 순서가 기본이에요. 판단(마름모)은 그 판단에 필요한 값이 준비된 뒤에 와야 하고, 괄호 안의 화살표는 '그 경우 어디로 돌아가는지'를 알려줘요.",
    "signal": "판단 블록 앞에 필요한 값이 있는지 확인",
    "open": null
  },
  "score": 1,
  "total": 6,
  "passed": false,
  "takeaway": "무엇을 '찾는지'(제목으로 찾기 → 딕셔너리), 어떤 '순서'로 꺼내는지(먼저 온 순 → 큐, 최근 순 → 스택)를 보면 자료구조가 정해져요.",
  "first_clear": false,
  "rewards": {},
  "new_badges": [],
  "user": "<User 객체>"
}
```

## 9. 가상 프로젝트 (Top-down)

### `GET /api/projects`

프로젝트 목록 + 이어서 할 프로젝트

- 인증: **사용자**

응답 예시 `200`

```json
{
  "themes": {
    "school": "학교",
    "life": "생활",
    "shop": "가게",
    "game": "게임"
  },
  "projects": [
    {
      "id": "proj_grades",
      "title": "우리 반 성적 리포트",
      "emoji": "📊",
      "theme": "school",
      "level": 1,
      "goal": "학생별 과목 점수를 받아 평균과 등급을 계산하고, 1등 학생을 알려주는 리포트 프로그램",
      "uses": [
        "딕셔너리",
        "리스트",
        "... 외 2개"
      ],
      "tasks_cleared": 0,
      "tasks_total": 3,
      "completed": false,
      "steps_done": [],
      "next_step": "brief",
      "last_at": ""
    },
    {
      "id": "proj_todo",
      "title": "실행 취소가 되는 할 일 앱",
      "emoji": "✅",
      "theme": "life",
      "level": 2,
      "goal": "'add 할일', 'done 할일', 'undo' 명령을 처리하는 할 일 관리 프로그램. 실수로 지워도 undo로 되돌릴 수 있어요.",
      "uses": [
        "리스트",
        "스택",
        "... 외 1개"
      ],
      "tasks_cleared": 0,
      "tasks_total": 2,
      "completed": false,
      "steps_done": [],
      "next_step": "brief",
      "last_at": ""
    },
    "... 외 2개"
  ],
  "current": null,
  "my_level": 0
}
```

### `POST /api/projects/generate`

AI 맞춤 프로젝트 생성 (주제 = 내 관심사)

- 인증: **사용자**
- **[변경 v0.3]** 주제는 프론트가 보내지 않습니다. 백엔드가 DB 의 `users.interest_text` 로 정하고(여러 개면 그중 하나), 관심사가 없으면(`has_interest=false`) 랜덤 주제 목록(`interest_topics`)에서 하나 고릅니다. 수준 · 틀린 개념도 함께 프롬프트에 넣습니다 (중간보고서 3.3 ① 문제 생성).
- **[변경 v0.3]** `theme` 요청 필드는 더 이상 쓰지 않습니다 (프론트의 '관심 테마' 버튼 삭제). 응답에 `topic` 추가.
- **[변경 v0.4]** 난이도별 문제 형태
  - 초급(`level=1`): 한 줄 빈칸 문제 — 기존 그대로
  - 중급(`level=2`): 함수 빈칸 문제 — 기존 그대로
  - **고급(`level=3`): 관심사로 정한 프로젝트 주제 + 그 주제에 맞는 요구사항.** 주제만 주는 것보다 무엇을 만들어야 하는지 분명하도록, AI 가 주제에 맞춘 요구사항 목록(3~6개 권장)을 만들어 `requirements` 로 내려줍니다. 초급 · 중급은 `requirements: null`.
  - `level=0`(아무거나)이면 실제로 고른 `project.level` 기준으로 위 규칙을 따릅니다.
  - 생성한 `topic` · `requirements` 는 회원 · 프로젝트별로 저장해, `GET /api/projects/{project_id}` 에서도 같은 값을 돌려주세요 (나중에 이어서 할 때 ① 의뢰서에 다시 표시).

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `level` | int | N | 0~3, 기본 0(내 수준/전체) |

요청 예시

```json
{
  "level": 0
}
```

**응답 추가 필드 `topic`**

| 필드 | 타입 | 설명 |
|---|---|---|
| `topic.text` | string | 이번 프로젝트의 주제 (예: `"게임"`) |
| `topic.source` | string | `interest` = 내 관심사에서 고름 / `random` = 관심사가 없어 랜덤 |
| `requirements` | string[] \| null | **[v0.4]** 고급(`level=3`)만. 주제에 맞는 요구사항 문장 목록. 초급 · 중급은 `null` |

고급(`level=3`) 응답 예시 `200`

```json
{
  "topic": { "text": "도서관 대출 관리", "source": "interest" },
  "requirements": [
    "'도서관 대출 관리'에서 다룰 데이터(이름 · 값 · 상태 등)를 정하고, 알맞은 자료구조에 담아 관리해요.",
    "새 항목을 추가하고, 필요 없는 항목은 삭제할 수 있어야 해요.",
    "조건(이름 · 범위 등)에 맞는 항목을 찾아 보여주는 검색 기능이 있어야 해요.",
    "결과를 기준에 따라 정렬하거나 순위를 매겨 출력해요.",
    "잘못된 입력이 들어와도 프로그램이 멈추지 않고 안내 문구를 보여줘요."
  ],
  "project_id": "proj_maze",
  "client": "…",
  "situation": "…",
  "project": { "id": "proj_maze", "level": 3, "…": "…" }
}
```

초급 · 중급 응답 예시 `200` (`requirements: null`)

응답 예시 `200`

```json
{
  "topic": { "text": "게임", "source": "interest" },
  "project_id": "proj_todo",
  "client": "야근이 잦은 신입 사원",
  "situation": "나중에 기능을 더 붙일 수 있게 함수로 잘 나눠달래요.",
  "project": {
    "id": "proj_todo",
    "title": "실행 취소가 되는 할 일 앱",
    "emoji": "✅",
    "theme": "life",
    "level": 2,
    "goal": "'add 할일', 'done 할일', 'undo' 명령을 처리하는 할 일 관리 프로그램. 실수로 지워도 undo로 되돌릴 수 있어요.",
    "uses": [
      "리스트",
      "스택",
      "... 외 1개"
    ],
    "tasks_cleared": 0,
    "tasks_total": 2,
    "completed": false,
    "steps_done": [],
    "next_step": "brief",
    "last_at": ""
  }
}
```

### `GET /api/projects/{project_id}`

프로젝트 상세 (의뢰서 · 설계도 · 코드 · 과제)

- 인증: **사용자**
- **[변경 v0.4]** 응답에 `topic`(object 또는 null) · `requirements`(string[] 또는 null) 추가. 고급 프로젝트를 생성했을 때 저장한 값을 그대로 돌려주고, 그 외에는 `null`. 프론트는 ① 의뢰서 단계에 요구사항을 표시합니다.

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `project_id` | path | 예: `proj_grades` |

응답 예시 `200`

```json
{
  "id": "proj_grades",
  "title": "우리 반 성적 리포트",
  "emoji": "📊",
  "theme": "school",
  "level": 1,
  "goal": "학생별 과목 점수를 받아 평균과 등급을 계산하고, 1등 학생을 알려주는 리포트 프로그램",
  "uses": [
    "딕셔너리",
    "리스트",
    "... 외 2개"
  ],
  "tasks_cleared": 0,
  "tasks_total": 3,
  "completed": false,
  "steps_done": [],
  "next_step": "brief",
  "last_at": "",
  "blueprint": {
    "data": [
      {
        "name": "scores",
        "type": "딕셔너리 {이름: [점수, ...]}",
        "desc": "학생 이름으로 점수 목록을 바로 찾는다"
      }
    ],
    "functions": [
      {
        "name": "average(nums)",
        "role": "점수 목록의 평균 (소수 첫째 자리)",
        "io": "[92, 88, 95] → 91.7"
      },
      {
        "name": "grade(avg)",
        "role": "평균을 등급으로 바꾼다",
        "io": "91.7 → 'A'"
      },
      "... 외 2개"
    ],
    "flow": [
      "점수 데이터 준비",
      "학생마다 평균 계산",
      "... 외 3개"
    ]
  },
  "code": "scores = {\n    \"민지\": [92, 88, 95],\n    \"철수\": [75, 80, 68],\n    \"영희\": [85, 91, 89],\n    \"하늘\": [60, 72, 58],\n}\n\n\ndef avera…",
  "core": [
    {
      "title": "이름으로 점수 묶기",
      "code": "scores = {\"민지\": [92, 88, 95], ...}",
      "explain": "학생 이름(키) → 점수 리스트(값). 이름으로 바로 찾고, items()로 모두 돌 수 있어요.",
      "links": [
        {
          "kind": "vocab",
          "id": "dict",
          "label": "📇 단어장: 딕셔너리 {키: 값}"
        },
        {
          "kind": "lesson",
          "id": "ds_dict",
          "label": "🧱 자료구조: 딕셔너리 (해시)"
        }
      ]
    },
    {
      "title": "평균 = 합계 ÷ 개수",
      "code": "round(sum(nums) / len(nums), 1)",
      "explain": "sum과 len으로 평균을 구하고 round로 소수 첫째 자리까지 남겨요. 빈 리스트는 0으로 나누기 오류가 나니 먼저 막아요.",
      "links": [
        {
          "kind": "vocab",
          "id": "sum_max_min",
          "label": "📇 단어장: sum() / max() / min()"
        },
        {
          "kind": "vocab",
          "id": "abs_round",
          "label": "📇 단어장: abs() / round()"
        }
      ]
    },
    "... 외 2개"
  ],
  "preview": "민지: 평균 91.7 / 등급 A\n철수: 평균 74.3 / 등급 C\n영희: 평균 88.3 / 등급 B\n하늘: 평균 63.3 / 등급 F\n1등: 민지",
  "tasks": [
    {
      "id": "tp_grades_s",
      "title": "S 등급 추가하기",
      "desc": "평균 95점 이상이면 'S' 등급을 주도록 `grade_plus(avg)`를 만드세요. 나머지 기준(90 A / 80 B / 70 C / 그 외 F)은 원래와 같아요.",
      "starter": "def grade_plus(avg):\n    # 'S' 기준을 어디에 넣어야 할까요?\n    if avg >= 90:\n        return \"A\"\n    elif avg >= 80:\n        return …",
      "exp": 25,
      "examples": [
        {
          "call": "grade_plus(97)",
          "expected": "'S'"
        },
        {
          "call": "grade_plus(91.7)",
          "expected": "'A'"
        }
      ],
      "hidden_count": 3,
      "hint_count": 2,
      "rules": [],
      "cleared": false
    },
    {
      "id": "tp_grades_subject",
      "title": "과목별 평균 구하기",
      "desc": "scores에서 **idx번째 과목**의 반 평균(소수 첫째 자리 반올림)을 돌려주는 `subject_average(scores, idx)`를 만드세요. 학생이 없으면 0을 돌려주세요.\n예: {\"a\": [90, 80…",
      "starter": "def subject_average(scores, idx):\n    # 각 학생의 nums[idx]를 모아 평균을 구하세요\n    pass\n",
      "exp": 30,
      "examples": [
        {
          "call": "subject_average({'a': [90, 80], 'b': [70, 60]}, 0)",
          "expected": "80.0"
        },
        {
          "call": "subject_average({'a': [90, 80], 'b': [70, 60]}, 1)",
          "expected": "70.0"
        }
      ],
      "hidden_count": 3,
      "hint_count": 2,
      "rules": [],
      "cleared": false
    },
    "... 외 1개"
  ],
  "explained": []
}
```

### `POST /api/projects/{project_id}/step`

Top-down 단계 완료 기록

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `project_id` | path | 프로젝트 id |

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `step` | string | Y | `brief` `blueprint` `code` `core` `final` |

요청 예시

```json
{
  "step": "brief"
}
```

응답 예시 `200`

```json
{
  "first": true,
  "progress": {
    "id": "proj_grades",
    "title": "우리 반 성적 리포트",
    "emoji": "📊",
    "theme": "school",
    "level": 1,
    "goal": "학생별 과목 점수를 받아 평균과 등급을 계산하고, 1등 학생을 알려주는 리포트 프로그램",
    "uses": [
      "딕셔너리",
      "리스트",
      "... 외 2개"
    ],
    "tasks_cleared": 0,
    "tasks_total": 3,
    "completed": false,
    "steps_done": [
      "brief"
    ],
    "next_step": "blueprint",
    "last_at": "2026-12-05T19:41:44"
  }
}
```

### `POST /api/projects/{project_id}/explain`

함수 하나를 내 말로 설명 → 채점

- 인증: **사용자**
- 비고: 없는 함수 → 404

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `project_id` | path | 프로젝트 id |

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `func` | string | Y | 함수 이름 (괄호 제외) |
| `text` | string | Y | 설명, 1~2000자 |

요청 예시

```json
{
  "func": "average",
  "text": "프로그램을 시작하는 함수"
}
```

응답 예시 `200`

```json
{
  "score": 20,
  "passed": false,
  "covered": [],
  "missing": [
    "무슨 일을 하는지 (역할)",
    "무엇을 받는지 (입력)",
    "... 외 1개"
  ],
  "tips": [
    "이 함수의 핵심 일을 한 문장으로 말해보세요. 힌트 단어: 점수, 목록, 평균",
    "'nums'를 받아서 ~한다처럼 입력을 말해보세요.",
    "... 외 1개"
  ],
  "model_answer": "average(nums)는 점수 목록의 평균 (소수 첫째 자리). 예를 들어 [92, 88, 95] → 91.7.",
  "engine": "rule",
  "first_clear": false,
  "rewards": {},
  "new_badges": [],
  "user": "<User 객체>"
}
```

### `GET /api/projects/{project_id}/final`

내가 통과한 과제 코드를 합친 완성 프로젝트

- 인증: **사용자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `project_id` | path | 프로젝트 id |

응답 예시 `200`

```json
{
  "code": "# ===== 코드깡 · 📊 우리 반 성적 리포트 완성본 =====\n# ① 원래 프로젝트\nscores = {\n    \"민지\": [92, 88, 95],\n    \"철수\": [75, 80, 68],\n    \"영희\": […",
  "parts": [
    {
      "task_id": "tp_grades_s",
      "no": 1,
      "title": "S 등급 추가하기",
      "included": false
    },
    {
      "task_id": "tp_grades_subject",
      "no": 2,
      "title": "과목별 평균 구하기",
      "included": false
    },
    "... 외 1개"
  ],
  "included": 0,
  "total": 3,
  "all_done": false,
  "title": "우리 반 성적 리포트",
  "emoji": "📊"
}
```

## 10. 깡교수님 코치 · 레벨 테스트 · 말로 설명하기

### `GET /api/placement`

레벨 테스트 문제

- 인증: **사용자**

응답 예시 `200`

```json
{
  "questions": [
    {
      "idx": 0,
      "level": "하",
      "question": "다음 코드의 출력은?",
      "code": "print(len([3, 1, 4, 1]))",
      "options": [
        "3",
        "4",
        "... 외 2개"
      ]
    },
    {
      "idx": 1,
      "level": "하",
      "question": "다음 코드의 출력은?",
      "code": "x = 7\nif x > 5:\n    print(\"크다\")\nelse:\n    print(\"작다\")",
      "options": [
        "크다",
        "작다",
        "... 외 2개"
      ]
    },
    "... 외 7개"
  ],
  "experience": [
    "코딩은 처음이에요",
    "조금 따라 해봤어요",
    "... 외 1개"
  ],
  "done": false
}
```

### `POST /api/placement`

레벨 테스트 제출 → 수준 판정 (User.placement_done = true)

- 인증: **사용자**

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `answers` | int[] | Y | 문항별 선택 index (최대 20개) |
| `experience` | int | N | 코딩 경험 0~2, 기본 1 |

요청 예시

```json
{
  "answers": [
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0,
    0
  ],
  "experience": 1
}
```

응답 예시 `200`

```json
{
  "score": 4,
  "max": 18,
  "ratio": 0.22,
  "level": 1,
  "level_label": "하",
  "level_key": "low",
  "per_level": {
    "하": {
      "correct": 1,
      "total": 3
    },
    "중": {
      "correct": 0,
      "total": 3
    },
    "상": {
      "correct": 1,
      "total": 3
    }
  },
  "review": [
    {
      "idx": 0,
      "ok": false,
      "answer": 1,
      "picked": 0
    },
    {
      "idx": 1,
      "ok": true,
      "answer": 0,
      "picked": 0
    },
    "... 외 7개"
  ],
  "recommend": {
    "level": "하",
    "level_num": 1,
    "level_key": "low",
    "level_source": "레벨 테스트 + 학습 기록",
    "overall": 14,
    "axes": {
      "concept": {
        "score": 25,
        "label": "개념 이해"
      },
      "code": {
        "score": 0,
        "label": "코드 구현"
      },
      "design": {
        "score": 0,
        "label": "설계"
      },
      "explain": {
        "score": null,
        "label": "설명력"
      }
    },
    "weakest": "코드 구현",
    "method": {
      "title": "개념 → 따라 하기 (Bottom-up)",
      "desc": "지금은 기초 개념을 탄탄히 다질 때예요. 작은 개념을 하나씩 익히고, 눈으로 따라간 뒤 직접 써보는 순서가 가장 빨라요.",
      "steps": [
        "개념 단어장 카드로 명령어 뜻부터 외우기",
        "알고리즘·자료구조 '하' 레슨을 ① 개념 → ③ 따라가기까지 천천히",
        "... 외 2개"
      ]
    },
    "actions": [
      {
        "title": "오답 복습: 딕셔너리 · 스택 · 단일 책임 원칙 · 흐름도 순서",
        "desc": "지난번에 막힌 개념부터 다시 풀면 같은 실수를 막을 수 있어요.",
        "open": {
          "tab": "tab-nav-notes"
        }
      },
      {
        "title": "레슨 과제 하나 직접 풀기",
        "desc": "코드 점수는 힌트·실패 횟수까지 반영돼요. 한 번에 통과하는 연습을 해봐요.",
        "open": {
          "tab": "tab-nav-algo"
        }
      },
      "... 외 2개"
    ],
    "weak": [
      "딕셔너리 · 스택 · 단일 책임 원칙 · 흐름도 순서",
      "코드 과제"
    ],
    "needs_placement": false,
    "engine": "rule",
    "project_code": {
      "score": null,
      "projects": []
    },
    "lesson_score": 0
  },
  "user": "<User 객체>"
}
```

### `GET /api/coach/recommend`

학습 기록 기반 맞춤 추천

- 인증: **사용자**

응답 예시 `200`

```json
{
  "level": "하",
  "level_num": 1,
  "level_key": "low",
  "level_source": "레벨 테스트 + 학습 기록",
  "overall": 14,
  "axes": {
    "concept": {
      "score": 25,
      "label": "개념 이해"
    },
    "code": {
      "score": 0,
      "label": "코드 구현"
    },
    "design": {
      "score": 0,
      "label": "설계"
    },
    "explain": {
      "score": null,
      "label": "설명력"
    }
  },
  "weakest": "코드 구현",
  "method": {
    "title": "개념 → 따라 하기 (Bottom-up)",
    "desc": "지금은 기초 개념을 탄탄히 다질 때예요. 작은 개념을 하나씩 익히고, 눈으로 따라간 뒤 직접 써보는 순서가 가장 빨라요.",
    "steps": [
      "개념 단어장 카드로 명령어 뜻부터 외우기",
      "알고리즘·자료구조 '하' 레슨을 ① 개념 → ③ 따라가기까지 천천히",
      "... 외 2개"
    ]
  },
  "actions": [
    {
      "title": "오답 복습: 딕셔너리 · 스택 · 단일 책임 원칙 · 흐름도 순서",
      "desc": "지난번에 막힌 개념부터 다시 풀면 같은 실수를 막을 수 있어요.",
      "open": {
        "tab": "tab-nav-notes"
      }
    },
    {
      "title": "레슨 과제 하나 직접 풀기",
      "desc": "코드 점수는 힌트·실패 횟수까지 반영돼요. 한 번에 통과하는 연습을 해봐요.",
      "open": {
        "tab": "tab-nav-algo"
      }
    },
    "... 외 2개"
  ],
  "weak": [
    "딕셔너리 · 스택 · 단일 책임 원칙 · 흐름도 순서",
    "코드 과제"
  ],
  "needs_placement": false,
  "engine": "rule",
  "project_code": {
    "score": null,
    "projects": []
  },
  "lesson_score": 0
}
```

### `GET /api/speech/topics`

말로 설명하기 주제 목록

- 인증: **사용자**

응답 예시 `200`

```json
{
  "topics": [
    {
      "id": "sp_stack",
      "title": "스택",
      "level": "하",
      "level_num": 1,
      "prompt": "스택이 무엇이고 언제 쓰는지 친구에게 설명하듯 말해보세요.",
      "kind": "concept",
      "checklist": [
        "나중에 넣은 것이 먼저 나온다 (LIFO)",
        "넣기 / 꺼내기 동작",
        "... 외 2개"
      ],
      "best": null,
      "tries": 0
    },
    {
      "id": "sp_queue",
      "title": "큐",
      "level": "하",
      "level_num": 1,
      "prompt": "큐가 무엇이고 스택과 무엇이 다른지 말해보세요.",
      "kind": "concept",
      "checklist": [
        "먼저 들어온 것이 먼저 나간다 (FIFO)",
        "뒤로 들어와 앞으로 나감",
        "... 외 2개"
      ],
      "best": null,
      "tries": 0
    },
    "... 외 9개"
  ],
  "average": null,
  "engine": "rule"
}
```

### `POST /api/speech/evaluate`

말로 설명한 내용(음성 인식 텍스트) 평가

- 인증: **사용자**

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `topic_id` | string | Y | 주제 id |
| `transcript` | string | Y | 인식된 텍스트, 최대 4000자 |
| `duration_sec` | float | N | 말한 시간(초) 0~900 |

요청 예시

```json
{
  "topic_id": "sp_stack",
  "transcript": "리스트는 여러 값을 순서대로 담는 자료구조입니다. 인덱스로 접근할 수 있어요.",
  "duration_sec": 30
}
```

응답 예시 `200`

```json
{
  "score": 26,
  "grade": "C",
  "breakdown": {
    "concept": {
      "score": 0,
      "max": 50,
      "label": "핵심 개념"
    },
    "structure": {
      "score": 7,
      "max": 20,
      "label": "설명 구조"
    },
    "accuracy": {
      "score": 15,
      "max": 15,
      "label": "정확성"
    },
    "delivery": {
      "score": 4,
      "max": 15,
      "label": "전달력"
    }
  },
  "strengths": [
    "끝까지 설명해본 것 자체가 좋은 연습이에요!"
  ],
  "improvements": [
    "'나중에 넣은 것이 먼저 나온다 (LIFO)' 이야기가 빠졌어요.",
    "'넣기 / 꺼내기 동작' 이야기가 빠졌어요.",
    "... 외 4개"
  ],
  "covered": [],
  "missing": [
    "나중에 넣은 것이 먼저 나온다 (LIFO)",
    "넣기 / 꺼내기 동작",
    "... 외 2개"
  ],
  "words": 10,
  "wpm": 20,
  "model_answer": "스택은 나중에 넣은 것이 먼저 나오는 LIFO 구조예요. 입구가 맨 위 한 곳뿐이라 append로 쌓고 pop으로 맨 위를 꺼내요. 브라우저 뒤로 가기나 실행 취소처럼 '가장 최근 것부터' 되돌릴 때 써요.",
  "engine": "rule",
  "best_before": null,
  "rewards": {},
  "new_badges": [],
  "user": "<User 객체>"
}
```

## 11. 하루 3제

### `GET /api/daily`

오늘의 3문제와 진행 상태

- 인증: **사용자**

응답 예시 `200`

```json
{
  "date": "2026-12-05",
  "items": [
    {
      "idx": 0,
      "ref": "vocab:return",
      "question": "다음 뜻에 맞는 것은? — \"함수의 결과값을 돌려준다\"",
      "options": [
        "in",
        "return",
        "... 외 2개"
      ],
      "title": "단어장 · return",
      "code": "",
      "open": {
        "kind": "vocab",
        "id": "return"
      },
      "result": null
    },
    {
      "idx": 1,
      "ref": "lesson:ds_stack:0",
      "question": "빈 스택에 1, 2, 3을 차례로 push한 뒤 pop을 두 번 하면 남는 값은?",
      "options": [
        "[1]",
        "[3]",
        "... 외 2개"
      ],
      "title": "자료구조 · 스택",
      "code": "",
      "open": {
        "kind": "lesson",
        "id": "ds_stack"
      },
      "result": null
    },
    "... 외 1개"
  ],
  "reward": {
    "exp": 30,
    "coins": 20,
    "hint": 1
  },
  "completed": false
}
```

### `POST /api/daily/answer`

하루 3제 답안 제출

- 인증: **사용자**
- 비고: 응답에 [공통 보상 필드](#공통-보상-필드) 포함
- **[변경 v0.3]** 틀리면 그 개념을 개념 단어장에 추가하고 응답에 `vocab_added` 를 넣어 주세요 → [vocab_added](#vocab_added--틀린-개념--개념-단어장-v03)

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `idx` | int | Y | 문제 번호 0~ |
| `choice` | int | Y | 선택한 보기 index |

요청 예시

```json
{
  "idx": 0,
  "choice": 0
}
```

응답 예시 `200`

```json
{
  "correct": false,
  "ref": "vocab:return",
  "answer": 1,
  "explain": "return: print는 화면에 보여줄 뿐이고, return은 값을 호출한 곳으로 돌려줘서 다른 계산에 다시 쓸 수 있게 해요.",
  "open": {
    "kind": "vocab",
    "id": "return"
  },
  "completed": false,
  "rewards": {},
  "new_badges": [],
  "user": "<User 객체>"
}
```

## 12. 관리자

> **[v0.3]** 관리자 페이지(dmin.html)는 GET /api/user/me 의 is_admin 이 true 인 계정(DB users.role = 'ADMIN')만 들어갈 수 있습니다. 프론트는 일반 회원이 주소로 직접 들어오면 안내 후 학습 화면으로 돌려보내지만, **보안은 백엔드가 책임져야 하므로** /api/admin/* 는 반드시 관리자 토큰이 아니면 403 을 돌려주세요.

### `GET /api/admin/users`

회원 목록

- 인증: **관리자**

응답 예시 `200`

```json
[
  "<User 객체>",
  "<User 객체>"
]
```

### `DELETE /api/admin/users/{target_id}`

회원 삭제

- 인증: **관리자**
- 비고: 본인 삭제 불가 → 400

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `target_id` | path | 회원 id (int) |

응답 예시 `200`

```json
{
  "success": true
}
```

### `POST /api/admin/users/{target_id}/admin`

관리자 권한 부여/해제

- 인증: **관리자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `target_id` | path | 회원 id |

**요청 Body**

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `is_admin` | bool | Y |  |

요청 예시

```json
{
  "is_admin": true
}
```

응답 예시 `200`

```json
{
  "success": true
}
```

### `POST /api/admin/users/{target_id}/reset-password`

비밀번호 초기화 → 임시 비밀번호 반환

- 인증: **관리자**

**파라미터**

| 이름 | 위치 | 설명 |
|---|---|---|
| `target_id` | path | 회원 id |

응답 예시 `200`

```json
{
  "temp_password": "example-only"
}
```

### `GET /api/system/status`

DB · AI 서버 연결 상태 (관리자용)

- 인증: **관리자**

응답 예시 `200`

```json
{
  "db": {
    "ok": true,
    "dialect": "sqlite",
    "url": "sqlite:///example.db"
  },
  "ai": {
    "engine": "rule",
    "model": "Qwen/Qwen2.5-Coder-7B-Instruct",
    "base_url": null,
    "enabled": false,
    "cooling_down": false,
    "last_error": null,
    "ok": null,
    "note": "AI_ENGINE=rule (규칙 기반). LLM을 쓰려면 .env 에 AI_ENGINE=llm 과 AI_BASE_URL 을 설정하세요."
  }
}
```

## DB (MariaDB) 참고

- 위 응답의 진행도/보상 값(`exp`, `coins`, 출석, 퀘스트, 오답, 단어 학습 상태 등)은 회원별로 DB 에 저장되어야 합니다.
- 문자셋: `utf8mb4` / `utf8mb4_unicode_ci` (한글 · 이모지 포함).
- 레슨 · 퀴즈 · 프로젝트 · 설계 시나리오 · 기본 단어 같은 학습 콘텐츠는 DB 또는 서버 코드 어디에 두어도 되며, 응답 형식만 위와 같으면 됩니다.

## 변경 이력

| 버전 | 날짜 | 내용 |
|---|---|---|
| v0.1 | 2026-12-05 | 프론트엔드 기준 초안 작성 |
| v0.2 | 2026-12-05 | 관심사 추가: User `has_interest` · `interest_text`, `GET /api/interests/topics`, `POST /api/user/interest` |
| v0.4 | 2026-12-06 | 난이도별 문제 형태 정리 (초급 한 줄 빈칸 · 중급 함수 빈칸 · 고급 관심사 주제 + 요구사항). `POST /api/projects/generate` · `GET /api/projects/{project_id}` 응답에 `requirements` 추가 |
