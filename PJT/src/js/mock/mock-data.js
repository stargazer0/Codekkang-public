// 자동 생성된 임시(mock) 응답 데이터 - 백엔드 연동 후에는 사용하지 않음
// 형식: { method, path, body(요청 예시), status, data(응답 예시) }
window.MOCK_FIXTURES = [
 {
  "method": "GET",
  "path": "/api/health",
  "body": null,
  "status": 200,
  "data": {
   "ok": true,
   "db": "sqlite",
   "ai": "rule"
  }
 },
 {
  "method": "POST",
  "path": "/api/auth/register",
  "body": {
   "username": "demo",
   "password": "example-only",
   "nickname": "데모학생"
  },
  "status": 200,
  "data": {
   "token": "demo-token",
   "user": {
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
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/auth/login",
  "body": {
   "username": "demo",
   "password": "example-only"
  },
  "status": 200,
  "data": {
   "token": "demo-token",
   "user": {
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
    "created_at": "2026-12-05T19:41:43"
   },
   "password_initialized": false
  }
 },
 {
  "method": "GET",
  "path": "/api/user/me",
  "body": null,
  "status": 200,
  "data": {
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
   "created_at": "2026-12-05T19:41:43"
  }
 },
 {
  "method": "GET",
  "path": "/api/user",
  "body": null,
  "status": 200,
  "data": {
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
   "created_at": "2026-12-05T19:41:43"
  }
 },
 {
  "method": "GET",
  "path": "/api/home",
  "body": null,
  "status": 200,
  "data": {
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
 },
 {
  "method": "GET",
  "path": "/api/hints/unlocked",
  "body": null,
  "status": 200,
  "data": {}
 },
 {
  "method": "GET",
  "path": "/api/room",
  "body": null,
  "status": 200,
  "data": {
   "user": {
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
    "created_at": "2026-12-05T19:41:43"
   },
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
     {
      "id": "design",
      "title": "설계 시뮬레이션 1번 채점받기",
      "progress": 0,
      "target": 1,
      "done": false
     }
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
 },
 {
  "method": "GET",
  "path": "/api/quests",
  "body": null,
  "status": 200,
  "data": {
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
    {
     "id": "design",
     "title": "설계 시뮬레이션 1번 채점받기",
     "progress": 0,
     "target": 1,
     "done": false
    }
   ],
   "all_done": false,
   "claimed": false,
   "chest_reward": {
    "exp": 20,
    "coins": 30,
    "hint": 2
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/league",
  "body": null,
  "status": 200,
  "data": {
   "week_start": "2026-11-30",
   "ranking": [],
   "me": null
  }
 },
 {
  "method": "GET",
  "path": "/api/system/status",
  "body": null,
  "status": 200,
  "data": {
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
 },
 {
  "method": "GET",
  "path": "/api/lessons?mode=algo",
  "body": null,
  "status": 200,
  "data": [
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
   {
    "id": "algo_binary",
    "mode": "algo",
    "title": "이진 탐색",
    "emoji": "✂️",
    "level": 2,
    "summary": "정렬된 데이터를 반씩 잘라내며 아주 빠르게 찾는 탐색",
    "complexity": "O(log n)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   },
   {
    "id": "algo_bubble",
    "mode": "algo",
    "title": "버블 정렬",
    "emoji": "🫧",
    "level": 2,
    "summary": "이웃한 두 값을 비교해 바꾸기를 반복해서, 큰 값이 거품처럼 뒤로 떠오르는 정렬",
    "complexity": "O(n²)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   },
   {
    "id": "algo_selection",
    "mode": "algo",
    "title": "선택 정렬",
    "emoji": "👆",
    "level": 2,
    "summary": "남은 것 중 가장 작은 값을 골라(선택) 앞자리부터 채워 나가는 정렬",
    "complexity": "O(n²)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   },
   {
    "id": "algo_recursion",
    "mode": "algo",
    "title": "재귀",
    "emoji": "🪆",
    "level": 3,
    "summary": "큰 문제를 같은 모양의 작은 문제로 쪼개, 함수가 자기 자신을 부르는 방법",
    "complexity": "문제마다 다름",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   }
  ]
 },
 {
  "method": "GET",
  "path": "/api/lessons?mode=ds",
  "body": null,
  "status": 200,
  "data": [
   {
    "id": "ds_list",
    "mode": "ds",
    "title": "리스트 (배열)",
    "emoji": "🚃",
    "level": 1,
    "summary": "번호(인덱스)가 붙은 칸에 순서대로 담는 가장 기본 그릇",
    "complexity": "번호로 읽기 O(1) · 맨 뒤 추가 O(1) · 중간 삽입/삭제 O(n)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   },
   {
    "id": "ds_stack",
    "mode": "ds",
    "title": "스택",
    "emoji": "🥞",
    "level": 1,
    "summary": "나중에 넣은 것을 먼저 꺼내는(LIFO) 쌓기 그릇",
    "complexity": "push O(1) · pop O(1) · 맨 위 보기 O(1)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   },
   {
    "id": "ds_queue",
    "mode": "ds",
    "title": "큐",
    "emoji": "🎫",
    "level": 2,
    "summary": "먼저 온 것을 먼저 처리하는(FIFO) 줄 서기 그릇",
    "complexity": "deque 기준: 넣기 O(1) · 앞에서 꺼내기 O(1)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   },
   {
    "id": "ds_dict",
    "mode": "ds",
    "title": "딕셔너리 (해시)",
    "emoji": "📒",
    "level": 2,
    "summary": "이름표(키)로 값을 곧바로 찾는 사전형 그릇",
    "complexity": "키로 찾기·넣기·지우기 평균 O(1)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   },
   {
    "id": "ds_set",
    "mode": "ds",
    "title": "집합",
    "emoji": "🫧",
    "level": 1,
    "summary": "중복을 허락하지 않는 순서 없는 모음",
    "complexity": "넣기·포함 검사 평균 O(1)",
    "task_cleared": false,
    "quiz_cleared": 0,
    "quiz_total": 2
   }
  ]
 },
 {
  "method": "GET",
  "path": "/api/lessons/algo_max",
  "body": null,
  "status": 200,
  "data": {
   "id": "algo_max",
   "mode": "algo",
   "title": "최댓값 찾기",
   "emoji": "🏔️",
   "level": 1,
   "summary": "모든 값을 한 번씩 보면서 '지금까지 가장 큰 값'을 기억하는 가장 기본적인 알고리즘",
   "concept": "데이터를 **처음부터 끝까지 한 번** 훑으면서, 지금까지 본 것 중 가장 큰 값을 `best`라는 변수에 기억해요. 새 값이 `best`보다 크면 바꿔치기! 이 '기억하면서 훑기' 패턴은 합계·개수 세기·최솟값 등 거의 모든 알고리즘의 뼈대예요.",
   "real_life": "줄 선 친구들 중 가장 키 큰 사람 찾기: 첫 사람을 기억해두고, 한 명씩 비교하며 더 크면 기억을 바꿔요.",
   "flow": [
    "시작",
    "첫 번째 값을 best에 저장",
    "남은 값 x를 하나씩 꺼낸다",
    "x > best 이면 best = x",
    "모두 봤으면 best를 돌려준다",
    "끝"
   ],
   "code": "def find_max(nums):\n    best = nums[0]          # 1) 첫 값을 기억\n    for x in nums[1:]:      # 2) 나머지를 하나씩\n        if x > best:        # 3) 더 크면\n            best = x        #    기억을 바꾼다\n    return best             # 4) 결과\n\nprint(find_max([3, 7, 2, 9, 4]))",
   "complexity": "O(n)",
   "trace": {
    "kind": "array",
    "frames": [
     {
      "arr": [
       3,
       7,
       2,
       9,
       4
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
       2,
       9,
       4
      ],
      "hl": [
       1
      ],
      "ok": [],
      "note": "7 > 3 → best = 7"
     },
     {
      "arr": [
       3,
       7,
       2,
       9,
       4
      ],
      "hl": [
       2
      ],
      "ok": [],
      "note": "2 > 7? 아니오 → 그대로 7"
     },
     {
      "arr": [
       3,
       7,
       2,
       9,
       4
      ],
      "hl": [
       3
      ],
      "ok": [],
      "note": "9 > 7 → best = 9"
     },
     {
      "arr": [
       3,
       7,
       2,
       9,
       4
      ],
      "hl": [
       4
      ],
      "ok": [
       3
      ],
      "note": "4 > 9? 아니오 → 최댓값은 9"
     }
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
      "n² 번 정도",
      "log n 번 정도"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:algo_max:1",
     "question": "best를 0으로 시작하면 어떤 입력에서 틀린 답이 나올까요?",
     "options": [
      "[1, 2, 3]",
      "[5]",
      "[-3, -1, -7]",
      "[0, 0]"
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
 },
 {
  "method": "GET",
  "path": "/api/lessons/algo_linear",
  "body": null,
  "status": 200,
  "data": {
   "id": "algo_linear",
   "mode": "algo",
   "title": "선형 탐색",
   "emoji": "🔦",
   "level": 1,
   "summary": "원하는 값을 찾을 때까지 앞에서부터 하나씩 확인하는 탐색",
   "concept": "정렬되지 않은 데이터에서 무언가를 찾는 가장 확실한 방법이에요. 앞에서부터 하나씩 확인하다가 **찾으면 즉시 멈추고(return)** 그 위치를 알려줘요. 끝까지 없으면 '없음'을 뜻하는 -1을 돌려주는 게 관례예요.",
   "real_life": "책장에서 제목으로 책 찾기: 왼쪽 끝부터 한 권씩 제목을 확인해요.",
   "flow": [
    "시작",
    "i = 0부터 마지막 위치까지 반복",
    "items[i] == target 이면 i를 돌려준다(종료)",
    "반복이 끝나면 -1을 돌려준다",
    "끝"
   ],
   "code": "def linear_search(items, target):\n    for i in range(len(items)):\n        if items[i] == target:\n            return i        # 찾으면 바로 끝\n    return -1               # 끝까지 없으면 -1\n\nprint(linear_search([4, 8, 1, 9, 6], 9))",
   "complexity": "O(n)",
   "trace": {
    "kind": "array",
    "frames": [
     {
      "arr": [
       4,
       8,
       1,
       9,
       6
      ],
      "hl": [
       0
      ],
      "ok": [],
      "note": "찾는 값 9 · 0번: 4 ≠ 9"
     },
     {
      "arr": [
       4,
       8,
       1,
       9,
       6
      ],
      "hl": [
       1
      ],
      "ok": [],
      "note": "1번: 8 ≠ 9"
     },
     {
      "arr": [
       4,
       8,
       1,
       9,
       6
      ],
      "hl": [
       2
      ],
      "ok": [],
      "note": "2번: 1 ≠ 9"
     },
     {
      "arr": [
       4,
       8,
       1,
       9,
       6
      ],
      "hl": [
       3
      ],
      "ok": [
       3
      ],
      "note": "3번: 9 == 9 → 찾았다! 3을 돌려주고 끝"
     }
    ]
   },
   "sim": null,
   "quiz": [
    {
     "ref": "lesson:algo_linear:0",
     "question": "선형 탐색에서 찾는 값이 맨 앞에 있을 때 비교 횟수는?",
     "options": [
      "1번",
      "n/2번",
      "n번",
      "찾을 수 없다"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:algo_linear:1",
     "question": "for문 안에서 `return -1`을 else 쪽에 쓰면 어떤 문제가 생길까요?",
     "options": [
      "아무 문제 없다",
      "첫 원소만 확인하고 끝나버린다",
      "무한 반복된다",
      "문법 오류가 난다"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_algo_count",
    "title": "값이 몇 번 나오는지 세기",
    "desc": "리스트 items와 값 target을 받아, target이 **몇 번 나오는지** 세어 돌려주는 함수 `count_of(items, target)`를 만드세요.\n선형 탐색처럼 하나씩 보되, 찾아도 멈추지 말고 끝까지 세야 해요. (.count()는 쓰지 마세요)",
    "starter": "def count_of(items, target):\n    # 여기에 코드를 작성하세요\n    pass\n",
    "exp": 20,
    "examples": [
     {
      "call": "count_of([1, 3, 1, 2, 1], 1)",
      "expected": "3"
     },
     {
      "call": "count_of(['a', 'b'], 'c')",
      "expected": "0"
     }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [
     "쓰지 않기: .count()"
    ],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/algo_binary",
  "body": null,
  "status": 200,
  "data": {
   "id": "algo_binary",
   "mode": "algo",
   "title": "이진 탐색",
   "emoji": "✂️",
   "level": 2,
   "summary": "정렬된 데이터를 반씩 잘라내며 아주 빠르게 찾는 탐색",
   "concept": "데이터가 **정렬되어 있다면** 가운데 값과 비교해서 찾는 값이 왼쪽 절반인지 오른쪽 절반인지 바로 알 수 있어요. 한 번 비교할 때마다 후보가 절반으로 줄어서, 100만 개도 약 20번이면 찾아요. 탐색 범위를 `lo`, `hi` 두 변수로 관리하는 게 핵심이에요.",
   "real_life": "사전에서 단어 찾기, 업다운 숫자 게임(1~100 중 정답을 7번 안에 맞히기)과 같은 원리예요.",
   "flow": [
    "시작",
    "lo = 0, hi = 마지막 위치",
    "lo ≤ hi 인 동안 반복",
    "mid = (lo + hi) // 2",
    "nums[mid] == target 이면 mid 반환",
    "nums[mid] < target 이면 lo = mid + 1, 아니면 hi = mid - 1",
    "범위가 비면 -1 반환",
    "끝"
   ],
   "code": "def binary_search(nums, target):\n    lo, hi = 0, len(nums) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if nums[mid] == target:\n            return mid\n        elif nums[mid] < target:\n            lo = mid + 1     # 왼쪽 절반 버리기\n        else:\n            hi = mid - 1     # 오른쪽 절반 버리기\n    return -1\n\nprint(binary_search([1, 3, 5, 7, 9, 11, 13], 11))",
   "complexity": "O(log n)",
   "trace": {
    "kind": "array",
    "frames": [
     {
      "arr": [
       1,
       3,
       5,
       7,
       9,
       11,
       13
      ],
      "hl": [
       3
      ],
      "ok": [],
      "dim": [],
      "note": "찾는 값 11 · lo=0, hi=6, mid=3 → 7 < 11 이라 오른쪽 절반으로"
     },
     {
      "arr": [
       1,
       3,
       5,
       7,
       9,
       11,
       13
      ],
      "hl": [
       5
      ],
      "ok": [],
      "dim": [
       0,
       1,
       2,
       3
      ],
      "note": "lo=4, hi=6, mid=5 → 11 == 11 찾았다!"
     },
     {
      "arr": [
       1,
       3,
       5,
       7,
       9,
       11,
       13
      ],
      "hl": [],
      "ok": [
       5
      ],
      "dim": [
       0,
       1,
       2,
       3
      ],
      "note": "비교 2번 만에 찾음 (선형 탐색이면 6번)"
     }
    ]
   },
   "sim": null,
   "quiz": [
    {
     "ref": "lesson:algo_binary:0",
     "question": "이진 탐색을 쓰기 위한 데이터의 필수 조건은?",
     "options": [
      "중복이 없어야 한다",
      "정렬되어 있어야 한다",
      "길이가 짝수여야 한다",
      "숫자만 있어야 한다"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:algo_binary:1",
     "question": "1,024개의 정렬된 데이터에서 이진 탐색은 최대 몇 번 정도 비교할까요?",
     "options": [
      "약 10번",
      "약 100번",
      "약 512번",
      "1,024번"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_algo_binary",
    "title": "이진 탐색 직접 구현하기",
    "desc": "오름차순으로 정렬된 리스트 nums에서 target의 위치(인덱스)를 돌려주는 `binary_search(nums, target)`를 만드세요. 없으면 -1을 돌려주세요.\n반드시 **while 반복과 lo/hi 범위**를 써서 반씩 줄여가며 찾아야 해요. (.index()나 in 은 쓰지 마세요)",
    "starter": "def binary_search(nums, target):\n    lo, hi = 0, len(nums) - 1\n    # 여기에 코드를 작성하세요\n    return -1\n",
    "exp": 30,
    "examples": [
     {
      "call": "binary_search([1, 3, 5, 7, 9, 11, 13], 11)",
      "expected": "5"
     },
     {
      "call": "binary_search([1, 3, 5, 7], 4)",
      "expected": "-1"
     }
    ],
    "hidden_count": 3,
    "hint_count": 2,
    "rules": [
     "꼭 쓰기: while 반복",
     "쓰지 않기: .index()",
     "쓰지 않기: in nums"
    ],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/algo_bubble",
  "body": null,
  "status": 200,
  "data": {
   "id": "algo_bubble",
   "mode": "algo",
   "title": "버블 정렬",
   "emoji": "🫧",
   "level": 2,
   "summary": "이웃한 두 값을 비교해 바꾸기를 반복해서, 큰 값이 거품처럼 뒤로 떠오르는 정렬",
   "concept": "옆자리끼리 비교해서 순서가 틀리면 **자리를 바꿔요(swap)**. 한 바퀴를 돌면 가장 큰 값이 맨 뒤로 확정돼요. 이걸 n-1 바퀴 반복하면 정렬 끝! 이중 반복이라 느리지만 '비교'와 '교환'이라는 정렬의 기본 동작을 익히기 좋아요.",
   "real_life": "키 순서로 줄 세우기: 옆 친구와 키를 비교해서 내가 더 크면 자리를 바꾸는 걸 반복해요.",
   "flow": [
    "시작",
    "바퀴 i = 0 ~ n-2 반복",
    "j = 0 ~ n-2-i 반복 (이미 확정된 뒤쪽은 제외)",
    "nums[j] > nums[j+1] 이면 두 값을 바꾼다",
    "한 바퀴마다 맨 뒤 하나가 확정",
    "끝"
   ],
   "code": "def bubble_sort(nums):\n    nums = nums[:]                    # 원본은 지키고 복사본 정렬\n    n = len(nums)\n    for i in range(n - 1):\n        for j in range(n - 1 - i):\n            if nums[j] > nums[j + 1]:\n                nums[j], nums[j + 1] = nums[j + 1], nums[j]   # swap\n    return nums\n\nprint(bubble_sort([5, 2, 4, 1]))",
   "complexity": "O(n²)",
   "trace": {
    "kind": "array",
    "frames": [
     {
      "arr": [
       5,
       2,
       4,
       1
      ],
      "hl": [
       0,
       1
      ],
      "ok": [],
      "note": "1바퀴: 5 > 2 → 바꾼다"
     },
     {
      "arr": [
       2,
       5,
       4,
       1
      ],
      "hl": [
       1,
       2
      ],
      "ok": [],
      "note": "5 > 4 → 바꾼다"
     },
     {
      "arr": [
       2,
       4,
       5,
       1
      ],
      "hl": [
       2,
       3
      ],
      "ok": [],
      "note": "5 > 1 → 바꾼다"
     },
     {
      "arr": [
       2,
       4,
       1,
       5
      ],
      "hl": [],
      "ok": [
       3
      ],
      "note": "1바퀴 끝: 가장 큰 5가 맨 뒤로 확정"
     },
     {
      "arr": [
       2,
       1,
       4,
       5
      ],
      "hl": [],
      "ok": [
       2,
       3
      ],
      "note": "2바퀴 끝: 4 확정 (2와 4 비교 → 그대로, 4와 1 → 바꿈)"
     },
     {
      "arr": [
       1,
       2,
       4,
       5
      ],
      "hl": [],
      "ok": [
       0,
       1,
       2,
       3
      ],
      "note": "3바퀴 끝: 정렬 완료!"
     }
    ]
   },
   "sim": null,
   "quiz": [
    {
     "ref": "lesson:algo_bubble:0",
     "question": "버블 정렬에서 1바퀴를 돌고 나면 확실히 알 수 있는 것은?",
     "options": [
      "가장 작은 값이 맨 앞에 있다",
      "가장 큰 값이 맨 뒤에 있다",
      "전체가 정렬되었다",
      "중간값이 가운데 있다"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:algo_bubble:1",
     "question": "파이썬에서 두 변수 a, b의 값을 바꾸는 올바른 코드는?",
     "options": [
      "a = b; b = a",
      "a, b = b, a",
      "swap(a, b)",
      "a == b"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_algo_bubble_desc",
    "title": "내림차순 버블 정렬",
    "desc": "숫자 리스트를 받아 **큰 수부터(내림차순)** 정렬한 새 리스트를 돌려주는 `bubble_sort_desc(nums)`를 만드세요.\nsort()와 sorted()는 쓰지 말고, 이웃끼리 비교·교환하는 버블 정렬로 구현하세요.",
    "starter": "def bubble_sort_desc(nums):\n    nums = nums[:]\n    n = len(nums)\n    # 여기에 코드를 작성하세요\n    return nums\n",
    "exp": 30,
    "examples": [
     {
      "call": "bubble_sort_desc([5, 2, 4, 1])",
      "expected": "[5, 4, 2, 1]"
     },
     {
      "call": "bubble_sort_desc([1])",
      "expected": "[1]"
     }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [
     "쓰지 않기: .sort()",
     "쓰지 않기: sorted()"
    ],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/algo_selection",
  "body": null,
  "status": 200,
  "data": {
   "id": "algo_selection",
   "mode": "algo",
   "title": "선택 정렬",
   "emoji": "👆",
   "level": 2,
   "summary": "남은 것 중 가장 작은 값을 골라(선택) 앞자리부터 채워 나가는 정렬",
   "concept": "'최솟값 찾기'를 반복하는 정렬이에요. 0번 자리에는 전체에서 가장 작은 값을, 1번 자리에는 나머지 중 가장 작은 값을… 이렇게 **자리 하나씩 확정**해요. 이미 배운 알고리즘(최솟값 찾기)을 부품으로 조립하는 좋은 예예요.",
   "real_life": "카드 정리: 펼쳐진 카드 중 가장 작은 숫자를 골라 왼쪽에 놓는 걸 반복해요.",
   "flow": [
    "시작",
    "자리 i = 0 ~ n-2 반복",
    "i ~ 끝 구간에서 최솟값의 위치 m 찾기",
    "nums[i]와 nums[m] 교환",
    "i번 자리 확정",
    "끝"
   ],
   "code": "def selection_sort(nums):\n    nums = nums[:]\n    n = len(nums)\n    for i in range(n - 1):\n        m = i                          # i~끝에서 최솟값 위치\n        for j in range(i + 1, n):\n            if nums[j] < nums[m]:\n                m = j\n        nums[i], nums[m] = nums[m], nums[i]\n    return nums\n\nprint(selection_sort([29, 10, 14, 37, 13]))",
   "complexity": "O(n²)",
   "trace": {
    "kind": "array",
    "frames": [
     {
      "arr": [
       29,
       10,
       14,
       37,
       13
      ],
      "hl": [
       1
      ],
      "ok": [],
      "note": "0번 자리: 전체 최솟값 10(1번)을 찾음"
     },
     {
      "arr": [
       10,
       29,
       14,
       37,
       13
      ],
      "hl": [
       4
      ],
      "ok": [
       0
      ],
      "note": "교환 → 10 확정. 1번 자리: 나머지 최솟값 13(4번)"
     },
     {
      "arr": [
       10,
       13,
       14,
       37,
       29
      ],
      "hl": [
       2
      ],
      "ok": [
       0,
       1
      ],
      "note": "교환 → 13 확정. 2번 자리: 최솟값 14는 이미 제자리"
     },
     {
      "arr": [
       10,
       13,
       14,
       37,
       29
      ],
      "hl": [
       4
      ],
      "ok": [
       0,
       1,
       2
      ],
      "note": "3번 자리: 최솟값 29(4번)"
     },
     {
      "arr": [
       10,
       13,
       14,
       29,
       37
      ],
      "hl": [],
      "ok": [
       0,
       1,
       2,
       3,
       4
      ],
      "note": "교환 → 정렬 완료!"
     }
    ]
   },
   "sim": null,
   "quiz": [
    {
     "ref": "lesson:algo_selection:0",
     "question": "선택 정렬의 안쪽 반복이 하는 일은 어떤 알고리즘과 같을까요?",
     "options": [
      "이진 탐색",
      "최솟값(위치) 찾기",
      "합계 구하기",
      "재귀 호출"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:algo_selection:1",
     "question": "[4, 1, 3]을 선택 정렬할 때 첫 번째 교환 후 리스트는?",
     "options": [
      "[1, 4, 3]",
      "[1, 3, 4]",
      "[3, 1, 4]",
      "[4, 1, 3]"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_algo_kth",
    "title": "k번째로 작은 값 찾기",
    "desc": "숫자 리스트 nums와 정수 k(1부터 시작)를 받아 **k번째로 작은 값**을 돌려주는 `kth_smallest(nums, k)`를 만드세요.\n선택 정렬을 **k번째 자리까지만** 진행하면 답이 나와요. sort()와 sorted()는 쓰지 마세요.",
    "starter": "def kth_smallest(nums, k):\n    nums = nums[:]\n    n = len(nums)\n    # 여기에 코드를 작성하세요\n",
    "exp": 30,
    "examples": [
     {
      "call": "kth_smallest([29, 10, 14, 37, 13], 1)",
      "expected": "10"
     },
     {
      "call": "kth_smallest([29, 10, 14, 37, 13], 3)",
      "expected": "14"
     }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [
     "쓰지 않기: .sort()",
     "쓰지 않기: sorted()"
    ],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/algo_recursion",
  "body": null,
  "status": 200,
  "data": {
   "id": "algo_recursion",
   "mode": "algo",
   "title": "재귀",
   "emoji": "🪆",
   "level": 3,
   "summary": "큰 문제를 같은 모양의 작은 문제로 쪼개, 함수가 자기 자신을 부르는 방법",
   "concept": "재귀 함수는 두 부분으로 설계해요. ① **종료 조건(base case)**: 더 쪼갤 필요 없이 바로 답하는 경우. ② **재귀 단계**: 문제를 한 단계 작게 만들어 자기 자신에게 맡기고 결과를 조합. 호출은 '호출 스택'에 쌓였다가, 종료 조건에 닿으면 거꾸로 답이 돌아와요.",
   "real_life": "마트료시카 인형: 인형을 열면 더 작은 인형이 있고, 가장 작은 인형(종료 조건)에 닿으면 멈춰요.",
   "flow": [
    "시작: fact(n) 호출",
    "n ≤ 1 이면 1을 돌려준다 (종료 조건)",
    "아니면 n × fact(n-1) 을 계산",
    "작은 문제의 답이 돌아오면 곱해서 돌려준다",
    "끝"
   ],
   "code": "def fact(n):\n    if n <= 1:              # ① 종료 조건\n        return 1\n    return n * fact(n - 1)  # ② 한 단계 작은 문제에 맡기기\n\nprint(fact(5))",
   "complexity": "문제마다 다름",
   "trace": {
    "kind": "stack",
    "frames": [
     {
      "arr": [
       "fact(3)"
      ],
      "hl": [
       0
      ],
      "ok": [],
      "note": "fact(3) 호출 → 3 × fact(2) 가 필요"
     },
     {
      "arr": [
       "fact(3)",
       "fact(2)"
      ],
      "hl": [
       1
      ],
      "ok": [],
      "note": "fact(2) 호출이 스택에 쌓임 → 2 × fact(1)"
     },
     {
      "arr": [
       "fact(3)",
       "fact(2)",
       "fact(1)"
      ],
      "hl": [
       2
      ],
      "ok": [],
      "note": "fact(1): 종료 조건! 1을 돌려줌"
     },
     {
      "arr": [
       "fact(3)",
       "fact(2) = 2"
      ],
      "hl": [
       1
      ],
      "ok": [],
      "note": "fact(2) = 2 × 1 = 2 (스택에서 빠짐)"
     },
     {
      "arr": [
       "fact(3) = 6"
      ],
      "hl": [],
      "ok": [
       0
      ],
      "note": "fact(3) = 3 × 2 = 6 완료"
     }
    ]
   },
   "sim": null,
   "quiz": [
    {
     "ref": "lesson:algo_recursion:0",
     "question": "재귀 함수에 종료 조건이 없으면 어떻게 될까요?",
     "options": [
      "0을 돌려준다",
      "자동으로 멈춘다",
      "호출이 끝없이 쌓여 RecursionError가 난다",
      "한 번만 실행된다"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:algo_recursion:1",
     "question": "def f(n): return 0 if n == 0 else n + f(n - 1) 일 때 f(4)의 값은?",
     "options": [
      "4",
      "10",
      "24",
      "0"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_algo_digitsum",
    "title": "자릿수 합을 재귀로 구하기",
    "desc": "0 이상의 정수 n을 받아 각 자릿수의 합을 돌려주는 `digit_sum(n)`을 **재귀로** 만드세요.\n예: digit_sum(1234) = 1+2+3+4 = 10\n힌트: n % 10 은 마지막 자릿수, n // 10 은 마지막 자릿수를 뗀 나머지예요.",
    "starter": "def digit_sum(n):\n    # 종료 조건\n\n    # 재귀 단계\n    pass\n",
    "exp": 30,
    "examples": [
     {
      "call": "digit_sum(1234)",
      "expected": "10"
     },
     {
      "call": "digit_sum(7)",
      "expected": "7"
     }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [
     "꼭 쓰기: digit_sum(n // 10) 재귀 호출"
    ],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/ds_list",
  "body": null,
  "status": 200,
  "data": {
   "id": "ds_list",
   "mode": "ds",
   "title": "리스트 (배열)",
   "emoji": "🚃",
   "level": 1,
   "summary": "번호(인덱스)가 붙은 칸에 순서대로 담는 가장 기본 그릇",
   "concept": "기차 칸처럼 **순서가 있는** 모음이에요. 번호로 바로 꺼내는 건 아주 빠르지만, 중간에 끼워넣거나 지우면 뒤쪽 칸을 전부 한 칸씩 밀어야 해서 느려요. 그래서 '맨 뒤에 추가'가 많은 작업에 잘 맞아요.",
   "real_life": "출석부, 장바구니 목록, 플레이리스트처럼 순서가 의미 있는 목록.",
   "flow": [
    "필요한 작업 파악",
    "순서가 중요하고 번호로 읽는다 → 리스트",
    "맨 뒤 추가는 append(), 맨 뒤 꺼내기는 pop()",
    "중간 삽입/삭제가 많다면 다른 구조 고려"
   ],
   "code": "playlist = [\"봄\", \"여름\"]\nplaylist.append(\"가을\")      # 맨 뒤 추가: 빠름\nplaylist.insert(0, \"겨울\")   # 맨 앞 삽입: 모두 한 칸씩 밀림\nprint(playlist[1], len(playlist))\nprint(playlist)",
   "complexity": "번호로 읽기 O(1) · 맨 뒤 추가 O(1) · 중간 삽입/삭제 O(n)",
   "trace": null,
   "sim": "list",
   "quiz": [
    {
     "ref": "lesson:ds_list:0",
     "question": "리스트 [10, 20, 30, 40]에서 insert(0, 5)를 하면 몇 개의 원소가 자리를 옮길까요?",
     "options": [
      "0개",
      "1개",
      "4개",
      "5개"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:ds_list:1",
     "question": "a = [1, 2, 3] 일 때 a[-1]의 값은?",
     "options": [
      "1",
      "3",
      "오류",
      "-1"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_ds_zeros",
    "title": "0을 뒤로 보내기",
    "desc": "숫자 리스트에서 **0이 아닌 값의 순서는 그대로** 두고 0만 모두 맨 뒤로 보낸 새 리스트를 돌려주는 `move_zeros(nums)`를 만드세요.\n예: [0, 1, 0, 3, 12] → [1, 3, 12, 0, 0]",
    "starter": "def move_zeros(nums):\n    # 여기에 코드를 작성하세요\n    pass\n",
    "exp": 25,
    "examples": [
     {
      "call": "move_zeros([0, 1, 0, 3, 12])",
      "expected": "[1, 3, 12, 0, 0]"
     },
     {
      "call": "move_zeros([1, 2])",
      "expected": "[1, 2]"
     }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/ds_stack",
  "body": null,
  "status": 200,
  "data": {
   "id": "ds_stack",
   "mode": "ds",
   "title": "스택",
   "emoji": "🥞",
   "level": 1,
   "summary": "나중에 넣은 것을 먼저 꺼내는(LIFO) 쌓기 그릇",
   "concept": "접시를 쌓듯이 **맨 위에만** 넣고(push) 꺼내요(pop). 나중에 들어온 게 먼저 나가서 LIFO(Last In, First Out)라고 해요. '가장 최근 것으로 되돌아가기'가 필요한 곳 — 실행 취소, 뒤로 가기, 괄호 짝 검사, 함수 호출 스택 — 에 쓰여요. 파이썬에서는 리스트의 append()/pop()으로 만들어요.",
   "real_life": "웹 브라우저 뒤로 가기, 문서 편집기의 Ctrl+Z, 쌓인 접시.",
   "flow": [
    "빈 스택 만들기: stack = []",
    "넣기: stack.append(x)",
    "꺼내기: stack.pop() (비었는지 먼저 확인)",
    "맨 위 보기: stack[-1]"
   ],
   "code": "history = []\nhistory.append(\"홈\")\nhistory.append(\"검색\")\nhistory.append(\"상품\")\nprint(\"뒤로 가기:\", history.pop())\nprint(\"지금 페이지:\", history[-1])",
   "complexity": "push O(1) · pop O(1) · 맨 위 보기 O(1)",
   "trace": null,
   "sim": "stack",
   "quiz": [
    {
     "ref": "lesson:ds_stack:0",
     "question": "빈 스택에 1, 2, 3을 차례로 push한 뒤 pop을 두 번 하면 남는 값은?",
     "options": [
      "[1]",
      "[3]",
      "[1, 2]",
      "[2, 3]"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:ds_stack:1",
     "question": "다음 중 스택이 가장 잘 어울리는 기능은?",
     "options": [
      "은행 번호표 대기열",
      "실행 취소(Ctrl+Z)",
      "전화번호부 이름 검색",
      "중복 없는 출석 명단"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_ds_brackets",
    "title": "괄호 짝 검사기",
    "desc": "괄호 문자 `()[]{}`로만 이루어진 문자열 s를 받아, 모든 괄호가 올바르게 짝지어졌으면 True, 아니면 False를 돌려주는 `is_balanced(s)`를 만드세요.\n예: \"([]{})\" → True, \"([)]\" → False, \"((\" → False\n스택에 여는 괄호를 쌓고, 닫는 괄호가 나오면 맨 위와 짝이 맞는지 확인하세요.",
    "starter": "def is_balanced(s):\n    pairs = {')': '(', ']': '[', '}': '{'}\n    stack = []\n    # 여기에 코드를 작성하세요\n",
    "exp": 30,
    "examples": [
     {
      "call": "is_balanced('([]{})')",
      "expected": "True"
     },
     {
      "call": "is_balanced('([)]')",
      "expected": "False"
     }
    ],
    "hidden_count": 3,
    "hint_count": 2,
    "rules": [],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/ds_queue",
  "body": null,
  "status": 200,
  "data": {
   "id": "ds_queue",
   "mode": "ds",
   "title": "큐",
   "emoji": "🎫",
   "level": 2,
   "summary": "먼저 온 것을 먼저 처리하는(FIFO) 줄 서기 그릇",
   "concept": "줄 서기처럼 **뒤로 들어오고 앞으로 나가요**. 먼저 온 게 먼저 나가서 FIFO(First In, First Out)라고 해요. 순서대로 공평하게 처리해야 하는 곳 — 주문 대기열, 프린터 작업, 너비 우선 탐색(BFS) — 에 쓰여요. 리스트의 pop(0)은 매번 전체를 당겨서 느리므로 `collections.deque`의 append()/popleft()를 써요.",
   "real_life": "카페 주문 대기열, 놀이공원 줄, 프린터 인쇄 대기.",
   "flow": [
    "from collections import deque",
    "빈 큐 만들기: q = deque()",
    "넣기(맨 뒤): q.append(x)",
    "꺼내기(맨 앞): q.popleft()",
    "비었는지: if q:"
   ],
   "code": "from collections import deque\n\norders = deque()\norders.append(\"아메리카노\")\norders.append(\"라떼\")\norders.append(\"녹차\")\nprint(\"제조 시작:\", orders.popleft())\nprint(\"남은 주문:\", list(orders))",
   "complexity": "deque 기준: 넣기 O(1) · 앞에서 꺼내기 O(1)",
   "trace": null,
   "sim": "queue",
   "quiz": [
    {
     "ref": "lesson:ds_queue:0",
     "question": "빈 큐에 A, B, C를 차례로 넣고 하나를 꺼내면 나오는 것은?",
     "options": [
      "A",
      "B",
      "C",
      "꺼낼 수 없다"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:ds_queue:1",
     "question": "리스트로 큐를 만들 때 pop(0)이 느린 이유는?",
     "options": [
      "파이썬 버그라서",
      "맨 앞을 빼면 나머지를 모두 한 칸씩 당겨야 해서",
      "정렬을 다시 해서",
      "복사본을 만들어서"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_ds_lastcard",
    "title": "카드 돌리기 게임",
    "desc": "1부터 n까지 번호 카드가 1이 맨 위에 오도록 쌓여 있어요. 카드가 한 장 남을 때까지 다음을 반복해요.\n① 맨 위 카드를 버린다 → ② 그다음 맨 위 카드를 맨 아래로 옮긴다\n마지막에 남는 카드 번호를 돌려주는 `last_card(n)`을 큐(deque)로 만드세요.\n예: n=4 → 1234 → 342 → 24 → 4 ⇒ 4",
    "starter": "from collections import deque\n\ndef last_card(n):\n    q = deque(range(1, n + 1))\n    # 여기에 코드를 작성하세요\n",
    "exp": 30,
    "examples": [
     {
      "call": "last_card(4)",
      "expected": "4"
     },
     {
      "call": "last_card(1)",
      "expected": "1"
     }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [
     "꼭 쓰기: deque의 popleft()"
    ],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/ds_dict",
  "body": null,
  "status": 200,
  "data": {
   "id": "ds_dict",
   "mode": "ds",
   "title": "딕셔너리 (해시)",
   "emoji": "📒",
   "level": 2,
   "summary": "이름표(키)로 값을 곧바로 찾는 사전형 그릇",
   "concept": "키를 **해시 함수**로 계산해서 값이 있는 칸을 바로 찾아가요. 그래서 데이터가 아무리 많아도 키로 찾는 속도가 거의 일정해요. '무엇 → 무엇' 대응(학생→점수, 단어→뜻, 상품→재고)을 저장하거나, 등장 횟수를 셀 때 최고예요.",
   "real_life": "전화번호부(이름→번호), 사물함(번호→물건), 단어장(단어→뜻).",
   "flow": [
    "빈 딕셔너리: d = {}",
    "넣기/수정: d[키] = 값",
    "안전하게 읽기: d.get(키, 기본값)",
    "있는지 확인: 키 in d",
    "전체 순회: for 키, 값 in d.items()"
   ],
   "code": "stock = {\"사과\": 3, \"배\": 0}\nstock[\"귤\"] = 5                       # 새 키 추가\nstock[\"사과\"] -= 1                    # 값 수정\nprint(stock.get(\"포도\", 0))            # 없는 키는 기본값\nfor name, cnt in stock.items():\n    print(name, cnt)",
   "complexity": "키로 찾기·넣기·지우기 평균 O(1)",
   "trace": null,
   "sim": "dict",
   "quiz": [
    {
     "ref": "lesson:ds_dict:0",
     "question": "학생 10만 명 중 이름으로 점수를 자주 찾아야 해요. 가장 알맞은 자료구조는?",
     "options": [
      "리스트에 (이름, 점수)를 저장",
      "딕셔너리 {이름: 점수}",
      "스택",
      "큐"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:ds_dict:1",
     "question": "d = {'a': 1} 일 때 d['b'] 를 실행하면?",
     "options": [
      "None",
      "0",
      "KeyError 오류",
      "빈 문자열"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_ds_wordcount",
    "title": "단어 빈도수 세기",
    "desc": "공백으로 구분된 문장 text를 받아 `{단어: 등장 횟수}` 딕셔너리를 돌려주는 `count_words(text)`를 만드세요.\n대소문자는 구분하지 않고 **모두 소문자로** 세요.\n예: \"Hi hi Py\" → {'hi': 2, 'py': 1}",
    "starter": "def count_words(text):\n    counts = {}\n    # 여기에 코드를 작성하세요\n    return counts\n",
    "exp": 30,
    "examples": [
     {
      "call": "count_words('Hi hi Py')",
      "expected": "{'hi': 2, 'py': 1}"
     },
     {
      "call": "count_words('a b a c a')",
      "expected": "{'a': 3, 'b': 1, 'c': 1}"
     }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [],
    "cleared": false
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/lessons/ds_set",
  "body": null,
  "status": 200,
  "data": {
   "id": "ds_set",
   "mode": "ds",
   "title": "집합",
   "emoji": "🫧",
   "level": 1,
   "summary": "중복을 허락하지 않는 순서 없는 모음",
   "concept": "같은 값은 한 번만 저장돼요. 딕셔너리처럼 해시를 써서 '이 값이 있나?'를 아주 빠르게 답해요. **중복 제거**, **방문 여부 기록**, 두 모음의 **공통/차이**(교집합 &, 합집합 |, 차집합 -) 계산에 써요. 순서가 없으므로 인덱스로 꺼낼 수는 없어요.",
   "real_life": "출석 도장(한 사람당 한 번), 이미 본 영상 목록, 두 친구의 공통 관심사.",
   "flow": [
    "빈 집합: s = set()  (주의: {}는 딕셔너리)",
    "넣기: s.add(x) — 이미 있으면 무시",
    "포함 검사: x in s",
    "공통: a & b · 합치기: a | b · 빼기: a - b"
   ],
   "code": "visited = set()\nfor page in [\"홈\", \"검색\", \"홈\", \"상품\", \"검색\"]:\n    visited.add(page)\nprint(len(visited))\n\na = {\"게임\", \"음악\", \"코딩\"}\nb = {\"코딩\", \"운동\", \"음악\"}\nprint(sorted(a & b))",
   "complexity": "넣기·포함 검사 평균 O(1)",
   "trace": null,
   "sim": "set",
   "quiz": [
    {
     "ref": "lesson:ds_set:0",
     "question": "set([3, 1, 3, 2, 1])의 원소 개수는?",
     "options": [
      "5",
      "3",
      "2",
      "1"
     ],
     "cleared": false
    },
    {
     "ref": "lesson:ds_set:1",
     "question": "빈 집합을 만드는 올바른 코드는?",
     "options": [
      "s = {}",
      "s = []",
      "s = set()",
      "s = ()"
     ],
     "cleared": false
    }
   ],
   "task": {
    "id": "t_ds_common",
    "title": "공통 친구 찾기",
    "desc": "두 사람의 친구 목록 a, b(리스트, 중복이 있을 수 있음)를 받아 **둘 다 가진 친구**를 중복 없이 가나다/알파벳 순으로 정렬한 리스트로 돌려주는 `common_friends(a, b)`를 만드세요.",
    "starter": "def common_friends(a, b):\n    # 여기에 코드를 작성하세요\n    pass\n",
    "exp": 25,
    "examples": [
     {
      "call": "common_friends(['민지', '철수', '영희'], ['영희', '민지', '하늘'])",
      "expected": "['민지', '영희']"
     },
     {
      "call": "common_friends(['a', 'a', 'b'], ['a'])",
      "expected": "['a']"
     }
    ],
    "hidden_count": 2,
    "hint_count": 2,
    "rules": [],
    "cleared": false
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/quiz/check",
  "body": {
   "ref": "lesson:algo_max:0",
   "choice": 0
  },
  "status": 200,
  "data": {
   "correct": false,
   "answer": 1,
   "explain": "모든 값을 한 번씩 보므로 데이터 수에 비례해요. 그래서 시간 복잡도는 O(n)이에요.",
   "first_clear": false,
   "rewards": {},
   "new_badges": [],
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 25,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 70,
    "consumables": {
     "hint": 4,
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
    "attended_today": true,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": false,
    "created_at": "2026-12-05T19:41:43"
   },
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
 },
 {
  "method": "POST",
  "path": "/api/quiz/check",
  "body": {
   "ref": "lesson:algo_max:0",
   "choice": 1
  },
  "status": 200,
  "data": {
   "correct": true,
   "answer": 1,
   "explain": "모든 값을 한 번씩 보므로 데이터 수에 비례해요. 그래서 시간 복잡도는 O(n)이에요.",
   "first_clear": true,
   "rewards": {
    "exp": 5,
    "coins": 2
   },
   "new_badges": [
    {
     "id": "comeback",
     "name": "오답 극복",
     "emoji": "💪",
     "desc": "오답 노트 문제를 다시 풀어 해결",
     "reward": {
      "coins": 30,
      "hint": 1
     }
    }
   ],
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 5,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": false,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/tasks/t_algo_min/submit",
  "body": {
   "code": "def find_min(nums):\n    # 여기에 코드를 작성하세요\n    pass\n"
  },
  "status": 200,
  "data": {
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
    {
     "call": "숨은 테스트 1",
     "expected": null,
     "got": null,
     "ok": false,
     "hidden": true
    },
    {
     "call": "숨은 테스트 2",
     "expected": null,
     "got": null,
     "ok": false,
     "hidden": true
    }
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
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 5,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": false,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/hints/unlock",
  "body": {
   "scope": "task",
   "target_id": "t_algo_min",
   "level": 1
  },
  "status": 200,
  "data": {
   "hint": {
    "level": 1,
    "title": "1단계 힌트: 방향 잡기",
    "message": "best = nums[0] 으로 시작해서 for x in nums: 로 하나씩 비교해보세요. 최댓값과 비교 방향만 반대예요."
   },
   "newly_unlocked": true,
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": false,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/ai/hint",
  "body": {
   "task_id": "t_algo_min",
   "code": "",
   "error": "",
   "level": 1
  },
  "status": 200,
  "data": {
   "hint": "best = nums[0] 으로 시작해서 for x in nums: 로 하나씩 비교해보세요. 최댓값과 비교 방향만 반대예요.",
   "concept": "",
   "line": null,
   "level": 1,
   "engine": "rule"
  }
 },
 {
  "method": "POST",
  "path": "/api/user/attendance",
  "body": null,
  "status": 400,
  "data": {
   "detail": "오늘은 이미 출석했어요! 내일 또 만나요."
  }
 },
 {
  "method": "POST",
  "path": "/api/run",
  "body": {
   "code": "print('안녕, 코드깡!')"
  },
  "status": 200,
  "data": {
   "success": true,
   "error_stage": null,
   "output": "안녕, 코드깡!\n"
  }
 },
 {
  "method": "POST",
  "path": "/api/run",
  "body": {
   "code": "x = 3\nif x > 1\n    print(x)"
  },
  "status": 200,
  "data": {
   "success": false,
   "error_stage": "syntax",
   "line": 2,
   "concept": "콜론(:) 누락",
   "message": "2번째 줄 끝에 콜론(:)이 빠졌어요. if / for / while / def 줄은 항상 ':'로 끝나요.",
   "raw_error": "File \"main.py\", line 2\n    if x > 1\n            ^\nSyntaxError: expected ':'",
   "output": ""
  }
 },
 {
  "method": "GET",
  "path": "/api/vocab",
  "body": null,
  "status": 200,
  "data": {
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
    {
     "id": "range",
     "term": "range()",
     "cat": "basic",
     "meaning": "연속된 정수 범위를 만든다",
     "concept": "range(시작, 끝, 간격)에서 끝 숫자는 포함되지 않아요. for문과 함께 '몇 번 반복'을 표현할 때 써요.",
     "example": "print(list(range(1, 6, 2)))",
     "output": "[1, 3, 5]",
     "progress": null
    },
    {
     "id": "type",
     "term": "type()",
     "cat": "basic",
     "meaning": "값의 자료형을 알려준다",
     "concept": "값이 숫자(int), 글자(str), 리스트(list) 중 무엇인지 확인할 때 써요. 자료형이 헷갈리는 버그를 잡을 때 유용해요.",
     "example": "print(type(\"7\"), type(7))",
     "output": "<class 'str'> <class 'int'>",
     "progress": null
    },
    {
     "id": "int",
     "term": "int()",
     "cat": "basic",
     "meaning": "정수로 바꾼다",
     "concept": "글자 \"42\"를 계산 가능한 숫자 42로 바꾸거나, 실수의 소수점 아래를 버릴 때 써요.",
     "example": "print(int(\"42\") + 1, int(3.9))",
     "output": "43 3",
     "progress": null
    },
    {
     "id": "str",
     "term": "str()",
     "cat": "basic",
     "meaning": "문자열로 바꾼다",
     "concept": "숫자를 글자와 이어 붙이려면 먼저 글자로 바꿔야 해요. \"점수\" + 90 은 오류, \"점수\" + str(90) 은 OK.",
     "example": "print(\"Lv.\" + str(3))",
     "output": "Lv.3",
     "progress": null
    },
    {
     "id": "sum_max_min",
     "term": "sum() / max() / min()",
     "cat": "basic",
     "meaning": "합계 / 최댓값 / 최솟값",
     "concept": "숫자 모음의 통계를 한 번에 구해요. 직접 for문으로 구하는 원리를 알고 나면 이 함수로 짧게 쓰면 돼요.",
     "example": "nums = [4, 9, 2]\nprint(sum(nums), max(nums), min(nums))",
     "output": "15 9 2",
     "progress": null
    },
    {
     "id": "sorted",
     "term": "sorted()",
     "cat": "basic",
     "meaning": "정렬된 새 리스트를 돌려준다",
     "concept": "원본은 그대로 두고 정렬된 복사본을 만들어요. reverse=True면 내림차순, key=함수로 정렬 기준을 정할 수 있어요.",
     "example": "print(sorted([3, 1, 2], reverse=True))",
     "output": "[3, 2, 1]",
     "progress": null
    },
    {
     "id": "enumerate",
     "term": "enumerate()",
     "cat": "basic",
     "meaning": "번호와 값을 함께 꺼낸다",
     "concept": "for문에서 '몇 번째인지'와 '값'이 동시에 필요할 때 써요. 인덱스를 직접 관리하는 실수를 줄여줘요.",
     "example": "for i, name in enumerate([\"가\", \"나\"]):\n    print(i, name)",
     "output": "0 가\n1 나",
     "progress": null
    },
    {
     "id": "zip",
     "term": "zip()",
     "cat": "basic",
     "meaning": "여러 모음을 짝지어 묶는다",
     "concept": "이름 목록과 점수 목록처럼 같은 순서로 대응되는 데이터를 한 쌍씩 같이 돌릴 때 써요.",
     "example": "for n, s in zip([\"A\", \"B\"], [90, 80]):\n    print(n, s)",
     "output": "A 90\nB 80",
     "progress": null
    },
    {
     "id": "abs_round",
     "term": "abs() / round()",
     "cat": "basic",
     "meaning": "절댓값 / 반올림",
     "concept": "abs는 거리·차이처럼 부호가 필요 없는 값을, round(값, 자릿수)는 평균 같은 소수를 보기 좋게 만들 때 써요.",
     "example": "print(abs(-5), round(3.14159, 2))",
     "output": "5 3.14",
     "progress": null
    },
    {
     "id": "if",
     "term": "if / elif / else",
     "cat": "control",
     "meaning": "조건에 따라 갈 길을 나눈다",
     "concept": "흐름도의 마름모(판단)에 해당해요. 위에서부터 처음으로 참인 조건 한 곳만 실행돼요.",
     "example": "score = 85\nif score >= 90:\n    print(\"A\")\nelif score >= 80:\n    print(\"B\")\nelse:\n    print(\"C\")",
     "output": "B",
     "progress": null
    },
    {
     "id": "for",
     "term": "for",
     "cat": "control",
     "meaning": "모음의 원소를 하나씩 꺼내 반복한다",
     "concept": "반복 횟수나 대상이 정해져 있을 때 써요. '리스트의 모든 학생에 대해…'처럼 읽으면 돼요.",
     "example": "for x in [1, 2, 3]:\n    print(x * 10)",
     "output": "10\n20\n30",
     "progress": null
    },
    {
     "id": "while",
     "term": "while",
     "cat": "control",
     "meaning": "조건이 참인 동안 계속 반복한다",
     "concept": "언제 끝날지 미리 모를 때 써요. 반드시 조건이 언젠가 거짓이 되도록 값을 바꿔줘야 무한 루프를 피해요.",
     "example": "n = 3\nwhile n > 0:\n    print(n)\n    n -= 1",
     "output": "3\n2\n1",
     "progress": null
    },
    {
     "id": "break_continue",
     "term": "break / continue",
     "cat": "control",
     "meaning": "반복 탈출 / 이번 회차 건너뛰기",
     "concept": "break는 원하는 것을 찾았을 때 반복을 즉시 끝내고, continue는 이번 원소만 건너뛰고 다음으로 넘어가요.",
     "example": "for x in range(10):\n    if x == 3:\n        break\n    print(x)",
     "output": "0\n1\n2",
     "progress": null
    },
    {
     "id": "def",
     "term": "def",
     "cat": "control",
     "meaning": "함수(기능 묶음)를 만든다",
     "concept": "반복되는 작업에 이름을 붙여 묶어요. 설계에서 '한 함수 = 한 가지 책임'으로 나누면 코드가 읽기 쉬워져요.",
     "example": "def greet(name):\n    return \"안녕, \" + name\nprint(greet(\"파이\"))",
     "output": "안녕, 파이",
     "progress": null
    },
    {
     "id": "return",
     "term": "return",
     "cat": "control",
     "meaning": "함수의 결과값을 돌려준다",
     "concept": "print는 화면에 보여줄 뿐이고, return은 값을 호출한 곳으로 돌려줘서 다른 계산에 다시 쓸 수 있게 해요.",
     "example": "def double(x):\n    return x * 2\nprint(double(4) + 1)",
     "output": "9",
     "progress": null
    },
    {
     "id": "in",
     "term": "in",
     "cat": "control",
     "meaning": "포함되어 있는지 검사한다",
     "concept": "리스트는 처음부터 하나씩 찾아서(느림), 집합·딕셔너리는 해시로 바로 찾아서(빠름) 결과를 알려줘요.",
     "example": "print(\"b\" in [\"a\", \"b\"], 5 in {1, 2})",
     "output": "True False",
     "progress": null
    },
    {
     "id": "try",
     "term": "try / except",
     "cat": "control",
     "meaning": "오류가 나도 멈추지 않게 대비한다",
     "concept": "실패할 수 있는 작업(숫자 변환, 0 나누기)을 감싸서, 오류가 나면 except 쪽 대안 흐름으로 보내요.",
     "example": "try:\n    print(10 / 0)\nexcept ZeroDivisionError:\n    print(\"0으로 못 나눠요\")",
     "output": "0으로 못 나눠요",
     "progress": null
    },
    {
     "id": "list_index",
     "term": "리스트[인덱스]",
     "cat": "list",
     "meaning": "위치 번호로 원소를 꺼낸다",
     "concept": "인덱스는 0부터 시작해요. -1은 맨 뒤 원소예요. 번호로 바로 꺼내므로 아주 빨라요(O(1)).",
     "example": "a = [10, 20, 30]\nprint(a[0], a[-1])",
     "output": "10 30",
     "progress": null
    },
    {
     "id": "slice",
     "term": "슬라이싱 [a:b]",
     "cat": "list",
     "meaning": "일부 구간을 잘라낸다",
     "concept": "a번부터 b-1번까지 잘라 새 리스트를 만들어요. [::-1]은 뒤집기예요. 문자열에도 똑같이 써요.",
     "example": "a = [1, 2, 3, 4, 5]\nprint(a[1:4], a[::-1])",
     "output": "[2, 3, 4] [5, 4, 3, 2, 1]",
     "progress": null
    },
    {
     "id": "append",
     "term": ".append()",
     "cat": "list",
     "meaning": "리스트 맨 뒤에 추가한다",
     "concept": "결과를 모을 때 빈 리스트를 만들고 하나씩 append해요. 스택의 push와 같은 동작이에요.",
     "example": "a = []\na.append(1)\na.append(2)\nprint(a)",
     "output": "[1, 2]",
     "progress": null
    },
    {
     "id": "pop",
     "term": ".pop()",
     "cat": "list",
     "meaning": "원소를 꺼내면서 지운다",
     "concept": "pop()은 맨 뒤(스택의 pop), pop(0)은 맨 앞을 꺼내요. 맨 앞 꺼내기는 느려서 큐에는 deque를 써요.",
     "example": "a = [1, 2, 3]\nprint(a.pop(), a)",
     "output": "3 [1, 2]",
     "progress": null
    },
    {
     "id": "insert_remove",
     "term": ".insert() / .remove()",
     "cat": "list",
     "meaning": "중간에 끼워넣기 / 값으로 지우기",
     "concept": "insert(위치, 값)은 뒤 원소를 한 칸씩 밀고, remove(값)은 처음 만나는 그 값을 지워요. 둘 다 리스트가 길면 느려요.",
     "example": "a = [1, 3]\na.insert(1, 2)\na.remove(3)\nprint(a)",
     "output": "[1, 2]",
     "progress": null
    },
    {
     "id": "sort",
     "term": ".sort()",
     "cat": "list",
     "meaning": "리스트 자체를 정렬한다",
     "concept": "sorted()와 달리 원본을 바꾸고 None을 돌려줘요. a = a.sort()라고 쓰면 a가 None이 되는 실수에 주의!",
     "example": "a = [3, 1, 2]\na.sort()\nprint(a)",
     "output": "[1, 2, 3]",
     "progress": null
    },
    {
     "id": "comprehension",
     "term": "리스트 컴프리헨션",
     "cat": "list",
     "meaning": "for문으로 리스트를 한 줄에 만든다",
     "concept": "[식 for 원소 in 모음 if 조건] 형태예요. '변환'과 '걸러내기'를 짧게 표현해요.",
     "example": "print([x * x for x in range(5) if x % 2 == 0])",
     "output": "[0, 4, 16]",
     "progress": null
    },
    {
     "id": "fstring",
     "term": "f-string",
     "cat": "string",
     "meaning": "문자열 안에 값을 끼워 넣는다",
     "concept": "f\"...{변수}...\"처럼 중괄호 안에 변수나 계산식을 넣어요. 숫자를 str()로 바꿀 필요가 없어요.",
     "example": "name, lv = \"파이\", 3\nprint(f\"{name}님 Lv.{lv + 1}\")",
     "output": "파이님 Lv.4",
     "progress": null
    },
    {
     "id": "split",
     "term": ".split()",
     "cat": "string",
     "meaning": "문자열을 쪼개 리스트로 만든다",
     "concept": "기준 글자를 넘기면 그걸로 나누고, 아무것도 안 넘기면 공백으로 나눠요. 입력 데이터를 파싱할 때 필수예요.",
     "example": "print(\"a,b,c\".split(\",\"))",
     "output": "['a', 'b', 'c']",
     "progress": null
    },
    {
     "id": "join",
     "term": ".join()",
     "cat": "string",
     "meaning": "리스트를 하나의 문자열로 잇는다",
     "concept": "split의 반대예요. \"구분자\".join(리스트) 순서로 써요. 리스트 원소는 모두 문자열이어야 해요.",
     "example": "print(\"-\".join([\"2026\", \"11\", \"24\"]))",
     "output": "2026-11-24",
     "progress": null
    },
    {
     "id": "strip_replace",
     "term": ".strip() / .replace()",
     "cat": "string",
     "meaning": "양끝 공백 제거 / 글자 바꾸기",
     "concept": "사용자 입력은 앞뒤 공백이 섞이기 쉬워서 strip으로 정리해요. replace(찾을 것, 바꿀 것)는 모든 곳을 바꿔요.",
     "example": "print(\"  hi  \".strip().replace(\"h\", \"H\"))",
     "output": "Hi",
     "progress": null
    },
    {
     "id": "upper_lower",
     "term": ".upper() / .lower()",
     "cat": "string",
     "meaning": "대문자로 / 소문자로",
     "concept": "대소문자 구분 없이 비교하고 싶을 때 둘 다 lower()로 맞춘 다음 비교해요.",
     "example": "print(\"Py\".upper(), \"Py\".lower())",
     "output": "PY py",
     "progress": null
    },
    {
     "id": "dict",
     "term": "딕셔너리 {키: 값}",
     "cat": "dict",
     "meaning": "이름표(키)로 값을 찾는 사전",
     "concept": "해시 테이블이라 키로 바로 찾아요(평균 O(1)). '학생 이름 → 점수'처럼 대응 관계를 저장할 때 써요.",
     "example": "score = {\"민지\": 90}\nscore[\"철수\"] = 80\nprint(score[\"철수\"])",
     "output": "80",
     "progress": null
    },
    {
     "id": "get",
     "term": ".get()",
     "cat": "dict",
     "meaning": "키가 없으면 기본값을 돌려준다",
     "concept": "d[키]는 없는 키면 KeyError지만 d.get(키, 기본값)은 안전해요. 개수 세기 d[k] = d.get(k, 0) + 1 패턴이 유명해요.",
     "example": "d = {\"a\": 1}\nprint(d.get(\"b\", 0))",
     "output": "0",
     "progress": null
    },
    {
     "id": "items",
     "term": ".items() / .keys() / .values()",
     "cat": "dict",
     "meaning": "키-값 쌍 / 키들 / 값들",
     "concept": "딕셔너리를 for문으로 돌 때 무엇이 필요한지에 따라 골라 써요. items()는 (키, 값)을 한 번에 꺼내요.",
     "example": "for k, v in {\"a\": 1, \"b\": 2}.items():\n    print(k, v)",
     "output": "a 1\nb 2",
     "progress": null
    },
    {
     "id": "set",
     "term": "집합 set()",
     "cat": "dict",
     "meaning": "중복 없는 모음",
     "concept": "같은 값을 한 번만 저장하고 순서가 없어요. 중복 제거, 포함 여부 검사, 교집합(&)·합집합(|)에 써요.",
     "example": "print(sorted(set([3, 1, 3, 2, 1])))",
     "output": "[1, 2, 3]",
     "progress": null
    },
    {
     "id": "algorithm",
     "term": "알고리즘",
     "cat": "concept",
     "meaning": "문제를 푸는 정확한 단계의 순서",
     "concept": "요리 레시피처럼 입력 → 단계별 처리 → 출력이 명확해야 해요. 같은 문제도 알고리즘에 따라 속도가 크게 달라요.",
     "example": "# 최댓값 찾기 알고리즘\n# 1) 첫 값을 최댓값으로 둔다\n# 2) 나머지를 하나씩 비교해 더 크면 바꾼다",
     "output": "",
     "progress": null
    },
    {
     "id": "bigo",
     "term": "시간 복잡도 O( )",
     "cat": "concept",
     "meaning": "데이터가 늘 때 걸리는 시간의 증가 정도",
     "concept": "O(1)은 항상 일정, O(n)은 데이터에 비례, O(log n)은 반씩 줄여 아주 빠름, O(n²)은 이중 반복이라 급격히 느려져요.",
     "example": "# n = 1,000,000일 때 대략\n# O(log n) ≈ 20번, O(n) = 100만 번, O(n²) = 1조 번",
     "output": "",
     "progress": null
    },
    {
     "id": "data_structure",
     "term": "자료구조",
     "cat": "concept",
     "meaning": "데이터를 담고 꺼내는 방식(그릇)",
     "concept": "무엇을 자주 하는지(맨 뒤에 넣기? 이름으로 찾기? 먼저 온 것부터 꺼내기?)에 맞춰 그릇을 고르는 게 설계의 시작이에요.",
     "example": "# 순서 → 리스트, 마지막 것부터 → 스택\n# 먼저 온 것부터 → 큐, 이름으로 찾기 → 딕셔너리",
     "output": "",
     "progress": null
    },
    {
     "id": "recursion",
     "term": "재귀",
     "cat": "concept",
     "meaning": "함수가 자기 자신을 다시 부르는 것",
     "concept": "큰 문제를 같은 모양의 작은 문제로 쪼개요. 반드시 더 쪼개지 않고 바로 답하는 종료 조건(base case)이 있어야 해요.",
     "example": "def fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\nprint(fact(5))",
     "output": "120",
     "progress": null
    },
    {
     "id": "flowchart",
     "term": "흐름도(순서도)",
     "cat": "concept",
     "meaning": "처리 순서를 도형으로 그린 설계도",
     "concept": "타원=시작/끝, 평행사변형=입력/출력, 사각형=처리, 마름모=판단이에요. 코드를 쓰기 전에 흐름부터 그리면 막힘이 줄어요.",
     "example": "시작 → 점수 입력 → [점수 ≥ 60?] → 예: 합격 출력 / 아니오: 불합격 출력 → 끝",
     "output": "",
     "progress": null
    },
    {
     "id": "decomposition",
     "term": "문제 분해",
     "cat": "concept",
     "meaning": "큰 기능을 작은 함수들로 나누기",
     "concept": "'성적 관리'를 입력 받기 / 평균 계산 / 등급 매기기 / 출력하기처럼 쪼개면 각 함수를 따로 만들고 테스트할 수 있어요.",
     "example": "def load(): ...\ndef average(scores): ...\ndef grade(avg): ...\ndef report(): ...",
     "output": "",
     "progress": null
    }
   ],
   "mastered_box": 3,
   "today": "2026-12-05"
  }
 },
 {
  "method": "GET",
  "path": "/api/vocab/lookup?q=list",
  "body": null,
  "status": 200,
  "data": {
   "match": null
  }
 },
 {
  "method": "POST",
  "path": "/api/vocab/custom",
  "body": {
   "term": "변수",
   "meaning": "값을 담는 상자",
   "note": "",
   "source": ""
  },
  "status": 200,
  "data": {
   "word": {
    "id": "u1",
    "term": "변수",
    "meaning": "값을 담는 상자",
    "note": "",
    "source": ""
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/vocab/print/review",
  "body": {
   "known": true
  },
  "status": 200,
  "data": {
   "success": true,
   "message": "",
   "rewards": {},
   "new_badges": [],
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": false,
    "created_at": "2026-12-05T19:41:43"
   },
   "word_id": "print",
   "box": 2,
   "next_review": "2026-12-06",
   "first_mastered": false
  }
 },
 {
  "method": "GET",
  "path": "/api/vocab/print/quiz",
  "body": null,
  "status": 200,
  "data": {
   "ref": "vocab:print",
   "question": "다음 뜻에 맞는 것은? — \"값을 화면에 출력한다\"",
   "options": [
    "print()",
    "len()",
    "enumerate()",
    "str()"
   ],
   "title": "단어장 · print()",
   "code": ""
  }
 },
 {
  "method": "DELETE",
  "path": "/api/vocab/custom/u1",
  "body": null,
  "status": 200,
  "data": {
   "success": true
  }
 },
 {
  "method": "GET",
  "path": "/api/wrong-notes",
  "body": null,
  "status": 200,
  "data": [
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
 },
 {
  "method": "POST",
  "path": "/api/wrong-notes/2/memo",
  "body": {
   "memo": "다음엔 인덱스 확인하기"
  },
  "status": 200,
  "data": {
   "success": true
  }
 },
 {
  "method": "GET",
  "path": "/api/design",
  "body": null,
  "status": 200,
  "data": [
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
   {
    "id": "design_wordquiz",
    "title": "출근길 단어 퀴즈 앱",
    "emoji": "🚇",
    "level": 2,
    "brief": "직장인을 위한 '하루 10단어' 퀴즈 앱을 만들어요. 틀린 단어를 다시 내주는 복습 기능이 핵심이에요. 데이터 설계와 퀴즈 진행 흐름을 정해보세요.",
    "passed": false
   },
   {
    "id": "design_maze",
    "title": "미로 탈출 로봇",
    "emoji": "🤖",
    "level": 3,
    "brief": "로봇이 미로에서 출구까지 가장 짧은 길을 찾아야 해요. 가까운 칸부터 퍼져나가며 찾는 너비 우선 탐색(BFS)을 설계해보세요.",
    "passed": false
   }
  ]
 },
 {
  "method": "GET",
  "path": "/api/design/design_library",
  "body": null,
  "status": 200,
  "data": {
   "id": "design_library",
   "title": "동네 도서관 대출 시스템",
   "emoji": "📚",
   "level": 1,
   "brief": "작은 동네 도서관에서 종이 대출 장부를 프로그램으로 바꾸고 싶어해요. 사서 선생님의 요청을 읽고 어떤 그릇(자료구조)에 무엇을 담을지, 대출 처리는 어떤 순서로 할지 설계해보세요.",
   "requirements": [
    "책 제목을 말하면 지금 빌릴 수 있는지 바로 알려줘야 해요.",
    "인기 책은 예약을 받고, 먼저 예약한 사람에게 먼저 빌려줘요.",
    "'최근 본 책' 화면은 가장 마지막에 본 책부터 보여줘요."
   ],
   "decisions": [
    {
     "question": "요구사항 1: '책 제목 → 대출 상태'를 바로 찾으려면 어떤 자료구조가 알맞을까요?",
     "options": [
      "리스트",
      "딕셔너리",
      "스택",
      "큐"
     ]
    },
    {
     "question": "요구사항 2: 예약자 명단은 어떤 자료구조로 관리할까요?",
     "options": [
      "큐",
      "스택",
      "집합",
      "정렬된 리스트"
     ]
    },
    {
     "question": "요구사항 3: '최근 본 책' 목록에 어울리는 자료구조는?",
     "options": [
      "큐",
      "집합",
      "스택",
      "딕셔너리"
     ]
    },
    {
     "question": "borrow_book(title) 함수가 맡을 책임으로 가장 알맞은 것은?",
     "options": [
      "회원가입과 로그인까지 처리한다",
      "책 상태를 확인하고 대출 처리만 한다",
      "전체 책 목록을 화면에 그린다",
      "도서관 운영 시간을 계산한다"
     ]
    }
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
     {
      "id": "a",
      "kind": "start",
      "text": "시작"
     },
     {
      "id": "c",
      "kind": "decision",
      "text": "책 상태가 '대출 가능'인가? (아니오 → 예약 큐에 넣고 안내)"
     },
     {
      "id": "e",
      "kind": "io",
      "text": "'대출 완료, 반납일: ○월 ○일'을 출력한다"
     },
     {
      "id": "d",
      "kind": "process",
      "text": "상태를 '대출 중'으로 바꾸고 반납 예정일을 기록한다"
     }
    ]
   },
   "passed": false
  }
 },
 {
  "method": "GET",
  "path": "/api/design/design_cafe",
  "body": null,
  "status": 200,
  "data": {
   "id": "design_cafe",
   "title": "카페 주문 키오스크",
   "emoji": "☕",
   "level": 1,
   "brief": "동네 카페 사장님이 키오스크 프로그램을 의뢰했어요. 메뉴판, 장바구니, 주문 대기열을 어떻게 담을지와 주문 흐름을 설계해보세요.",
   "requirements": [
    "메뉴 이름을 누르면 가격이 바로 나와야 해요.",
    "장바구니에서 '방금 담은 것 취소' 버튼을 지원해요.",
    "결제가 끝난 주문은 들어온 순서대로 만들어요.",
    "오늘 쿠폰을 쓴 회원은 다시 쓰지 못하게 막아요."
   ],
   "decisions": [
    {
     "question": "메뉴판(메뉴 이름 → 가격)을 담을 자료구조는?",
     "options": [
      "딕셔너리",
      "큐",
      "스택",
      "집합"
     ]
    },
    {
     "question": "'방금 담은 것 취소'를 쉽게 하려면 장바구니를 어떻게 다룰까요?",
     "options": [
      "맨 앞에서 꺼낸다",
      "맨 뒤에 넣고 맨 뒤에서 꺼낸다",
      "집합에 담는다",
      "매번 정렬한다"
     ]
    },
    {
     "question": "제조 대기 중인 주문을 담을 자료구조는?",
     "options": [
      "스택",
      "집합",
      "큐",
      "딕셔너리"
     ]
    },
    {
     "question": "'오늘 쿠폰을 쓴 회원' 목록에 가장 알맞은 자료구조는?",
     "options": [
      "리스트",
      "집합",
      "스택",
      "큐"
     ]
    }
   ],
   "flow": {
    "title": "손님 한 명의 주문 흐름",
    "blocks": [
     {
      "id": "e",
      "kind": "process",
      "text": "메뉴판에서 가격을 찾아 총액을 계산한다"
     },
     {
      "id": "c",
      "kind": "process",
      "text": "장바구니에 담는다"
     },
     {
      "id": "g",
      "kind": "end",
      "text": "끝 (주문은 제조 큐로)"
     },
     {
      "id": "d",
      "kind": "decision",
      "text": "더 담을까? (예 → 메뉴 고르기로 돌아감)"
     },
     {
      "id": "b",
      "kind": "io",
      "text": "메뉴를 고른다"
     },
     {
      "id": "f",
      "kind": "io",
      "text": "결제하고 주문 번호를 출력한다"
     },
     {
      "id": "a",
      "kind": "start",
      "text": "시작"
     }
    ]
   },
   "passed": false
  }
 },
 {
  "method": "GET",
  "path": "/api/design/design_wordquiz",
  "body": null,
  "status": 200,
  "data": {
   "id": "design_wordquiz",
   "title": "출근길 단어 퀴즈 앱",
   "emoji": "🚇",
   "level": 2,
   "brief": "직장인을 위한 '하루 10단어' 퀴즈 앱을 만들어요. 틀린 단어를 다시 내주는 복습 기능이 핵심이에요. 데이터 설계와 퀴즈 진행 흐름을 정해보세요.",
   "requirements": [
    "단어를 보여주면 뜻을 맞히는 퀴즈예요.",
    "틀린 단어는 먼저 틀린 것부터 다시 출제해요.",
    "이미 맞힌 단어는 중복 없이 '외운 단어'로 기록해요.",
    "출제 순서는 매번 섞어서 내요."
   ],
   "decisions": [
    {
     "question": "단어와 뜻을 함께 저장할 자료구조는?",
     "options": [
      "딕셔너리",
      "스택",
      "큐",
      "집합"
     ]
    },
    {
     "question": "'먼저 틀린 단어부터 다시 출제'에 맞는 자료구조는?",
     "options": [
      "스택",
      "큐",
      "집합",
      "정렬"
     ]
    },
    {
     "question": "'외운 단어' 기록에 알맞은 자료구조는?",
     "options": [
      "리스트",
      "큐",
      "집합",
      "스택"
     ]
    },
    {
     "question": "출제 순서를 섞으려면 단어들을 어떤 형태로 꺼내 섞을까요?",
     "options": [
      "딕셔너리 그대로 섞기",
      "집합으로 바꿔서 섞기",
      "리스트로 만들어서 섞기",
      "스택에 넣어서 섞기"
     ]
    }
   ],
   "flow": {
    "title": "퀴즈 한 판 진행 흐름",
    "blocks": [
     {
      "id": "a",
      "kind": "start",
      "text": "시작"
     },
     {
      "id": "f",
      "kind": "io",
      "text": "점수와 오답 개수를 출력한다"
     },
     {
      "id": "d",
      "kind": "decision",
      "text": "정답인가? (예 → 외운 단어 집합에 추가 / 아니오 → 오답 큐에 추가)"
     },
     {
      "id": "c",
      "kind": "io",
      "text": "단어 하나를 보여주고 뜻을 입력받는다"
     },
     {
      "id": "b",
      "kind": "process",
      "text": "단어 목록을 섞어서 출제 순서를 정한다"
     },
     {
      "id": "g",
      "kind": "end",
      "text": "끝"
     },
     {
      "id": "e",
      "kind": "decision",
      "text": "남은 단어가 있나? (예 → 다음 단어 출제로)"
     }
    ]
   },
   "passed": false
  }
 },
 {
  "method": "GET",
  "path": "/api/design/design_maze",
  "body": null,
  "status": 200,
  "data": {
   "id": "design_maze",
   "title": "미로 탈출 로봇",
   "emoji": "🤖",
   "level": 3,
   "brief": "로봇이 미로에서 출구까지 가장 짧은 길을 찾아야 해요. 가까운 칸부터 퍼져나가며 찾는 너비 우선 탐색(BFS)을 설계해보세요.",
   "requirements": [
    "미로는 격자 모양이고 벽(#)과 길(.)로 되어 있어요.",
    "출발점에서 가까운 칸부터 차례로 살펴봐요.",
    "한 번 간 칸은 다시 가지 않아요.",
    "출구에 도착하면 몇 칸 걸렸는지 알려줘요."
   ],
   "decisions": [
    {
     "question": "미로 지도(격자)를 담기에 알맞은 형태는?",
     "options": [
      "2차원 리스트",
      "집합 하나",
      "큐 하나",
      "숫자 하나"
     ]
    },
    {
     "question": "'가까운 칸부터 차례로' 살펴보려면 다음에 볼 칸들을 어디에 담을까요?",
     "options": [
      "스택",
      "큐",
      "집합",
      "정렬된 리스트"
     ]
    },
    {
     "question": "'이미 간 칸'을 기록하는 데 가장 알맞은 것은?",
     "options": [
      "리스트",
      "집합",
      "스택",
      "출력문"
     ]
    },
    {
     "question": "출구까지의 거리를 알려면 큐에 무엇을 함께 넣으면 좋을까요?",
     "options": [
      "칸의 색깔",
      "(행, 열, 지금까지 걸음 수)",
      "미로 전체 복사본",
      "아무것도 필요 없다"
     ]
    }
   ],
   "flow": {
    "title": "BFS 최단 거리 탐색 흐름",
    "blocks": [
     {
      "id": "d",
      "kind": "process",
      "text": "큐 맨 앞에서 칸 하나를 꺼낸다"
     },
     {
      "id": "a",
      "kind": "start",
      "text": "시작"
     },
     {
      "id": "c",
      "kind": "decision",
      "text": "큐가 비었나? (예 → '길 없음' 출력 후 끝)"
     },
     {
      "id": "f",
      "kind": "process",
      "text": "상하좌우 중 벽·방문하지 않은 칸을 걸음 수+1로 큐에 넣는다 (→ 큐 검사로)"
     },
     {
      "id": "g",
      "kind": "end",
      "text": "끝"
     },
     {
      "id": "b",
      "kind": "process",
      "text": "출발 칸을 (행, 열, 0)으로 큐에 넣고 방문 표시"
     },
     {
      "id": "e",
      "kind": "decision",
      "text": "꺼낸 칸이 출구인가? (예 → 걸음 수 출력 후 끝)"
     }
    ]
   },
   "passed": false
  }
 },
 {
  "method": "POST",
  "path": "/api/design/design_library/grade",
  "body": {
   "choices": [
    0,
    0,
    0
   ],
   "flow": []
  },
  "status": 200,
  "data": {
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
     "wrong_why": "내가 고른 '리스트': 리스트는 순서대로 담고 번호로 읽는 그릇이에요. 이름으로 찾거나 '이미 있나?'를 확인하려면 처음부터 하나씩 훑어야 해서 데이터가 많을수록 느려요. 이 요구사항에는 '딕셔너리'이(가) 더 알맞아요."
    },
    {
     "ok": true,
     "picked": 0,
     "answer": 0,
     "explain": "먼저 예약한 사람이 먼저 빌리는 FIFO 규칙이므로 큐가 딱 맞아요.",
     "concept": null
    },
    {
     "ok": false,
     "picked": 0,
     "answer": 2,
     "explain": "가장 마지막에 넣은 것을 가장 먼저 보여주는 LIFO 구조, 즉 스택이에요. (브라우저 '뒤로 가기'와 같은 원리)",
     "concept": {
      "name": "스택 (LIFO: 나중에 넣은 것 먼저)",
      "text": "한쪽 입구로만 넣고 빼는 그릇이에요. '최근 것부터', '방금 한 것 취소(undo)', '뒤로 가기'는 모두 스택이에요. 리스트의 append / pop이 그대로 스택이에요.",
      "signal": "'최근 ~부터', '취소', '되돌리기', '뒤로 가기'",
      "open": {
       "kind": "lesson",
       "id": "ds_stack"
      }
     },
     "wrong_why": "내가 고른 '큐': 큐는 먼저 들어온 것을 먼저 꺼내요(FIFO). '가장 최근 것부터'가 필요한 곳에 쓰면 순서가 반대가 돼요. 이 요구사항에는 '스택'이(가) 더 알맞아요."
    },
    {
     "ok": false,
     "picked": null,
     "answer": 1,
     "explain": "좋은 설계는 '함수 하나 = 책임 하나'예요. 대출 함수는 대출에 필요한 확인과 처리만 맡고, 다른 일은 다른 함수에 맡겨요.",
     "concept": {
      "name": "단일 책임 원칙 (함수 하나 = 일 하나)",
      "text": "함수는 이름이 말하는 한 가지 일만 해야 고치기 쉽고 재사용하기 좋아요. 대출 함수가 로그인까지 하면, 로그인 방식이 바뀔 때 대출 기능까지 망가질 수 있어요.",
      "signal": "함수 이름에 '그리고'가 들어가면 쪼갤 때",
      "open": null
     },
     "wrong_why": "이 결정을 고르지 않았어요. 모든 결정을 골라야 점수를 받을 수 있어요."
    }
   ],
   "flow_ok": false,
   "flow_position_ok": [
    false,
    false,
    false,
    false,
    false,
    false
   ],
   "correct_flow": [
    "a",
    "b",
    "c",
    "d",
    "e",
    "f"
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
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": false,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/projects",
  "body": null,
  "status": 200,
  "data": {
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
      "최댓값 찾기",
      "조건문"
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
      "문자열 나누기"
     ],
     "tasks_cleared": 0,
     "tasks_total": 2,
     "completed": false,
     "steps_done": [],
     "next_step": "brief",
     "last_at": ""
    },
    {
     "id": "proj_cafe",
     "title": "카페 주문 대기열 시뮬레이터",
     "emoji": "☕",
     "theme": "shop",
     "level": 2,
     "goal": "손님 주문의 총액을 계산하고, 주문이 들어온 순서대로 만들 때 각 음료가 몇 분에 완성되는지 시뮬레이션하는 프로그램",
     "uses": [
      "딕셔너리",
      "큐 (deque)",
      "누적 합"
     ],
     "tasks_cleared": 0,
     "tasks_total": 3,
     "completed": false,
     "steps_done": [],
     "next_step": "brief",
     "last_at": ""
    },
    {
     "id": "proj_maze",
     "title": "미로 최단 거리 내비게이션",
     "emoji": "🧭",
     "theme": "game",
     "level": 3,
     "goal": "벽(#)과 길(.)로 된 미로에서 S(출발)부터 E(출구)까지 가장 짧은 거리를 찾는 프로그램",
     "uses": [
      "2차원 리스트",
      "큐 (BFS)",
      "집합 (방문 기록)"
     ],
     "tasks_cleared": 0,
     "tasks_total": 3,
     "completed": false,
     "steps_done": [],
     "next_step": "brief",
     "last_at": ""
    }
   ],
   "current": null,
   "my_level": 0
  }
 },
 {
  "method": "GET",
  "path": "/api/projects/proj_grades",
  "body": null,
  "status": 200,
  "data": {
   "id": "proj_grades",
   "title": "우리 반 성적 리포트",
   "emoji": "📊",
   "theme": "school",
   "level": 1,
   "goal": "학생별 과목 점수를 받아 평균과 등급을 계산하고, 1등 학생을 알려주는 리포트 프로그램",
   "uses": [
    "딕셔너리",
    "리스트",
    "최댓값 찾기",
    "조건문"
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
     {
      "name": "top_student(scores)",
      "role": "평균이 가장 높은 학생 찾기",
      "io": "scores → '민지'"
     },
     {
      "name": "report(scores)",
      "role": "모든 결과를 화면에 출력",
      "io": "scores → (출력)"
     }
    ],
    "flow": [
     "점수 데이터 준비",
     "학생마다 평균 계산",
     "평균으로 등급 매기기",
     "최댓값 찾기로 1등 고르기",
     "리포트 출력"
    ]
   },
   "code": "scores = {\n    \"민지\": [92, 88, 95],\n    \"철수\": [75, 80, 68],\n    \"영희\": [85, 91, 89],\n    \"하늘\": [60, 72, 58],\n}\n\n\ndef average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 1)\n\n\ndef grade(avg):\n    if avg >= 90:\n        return \"A\"\n    elif avg >= 80:\n        return \"B\"\n    elif avg >= 70:\n        return \"C\"\n    return \"F\"\n\n\ndef top_student(scores):\n    best_name, best_avg = None, -1\n    for name, nums in scores.items():\n        avg = average(nums)\n        if avg > best_avg:\n            best_name, best_avg = name, avg\n    return best_name\n\n\ndef report(scores):\n    for name, nums in scores.items():\n        avg = average(nums)\n        print(f\"{name}: 평균 {avg} / 등급 {grade(avg)}\")\n    print(f\"1등: {top_student(scores)}\")\n\n\nreport(scores)\n",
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
    {
     "title": "위에서부터 첫 번째 참인 조건",
     "code": "if avg >= 90: ... elif avg >= 80: ...",
     "explain": "큰 기준부터 검사해야 해요. 순서를 거꾸로 쓰면 95점도 'C'가 될 수 있어요.",
     "links": [
      {
       "kind": "vocab",
       "id": "if",
       "label": "📇 단어장: if / elif / else"
      }
     ]
    },
    {
     "title": "1등 = 최댓값 찾기",
     "code": "if avg > best_avg:\n    best_name, best_avg = name, avg",
     "explain": "지금까지의 최고 기록을 기억하면서 한 명씩 비교해요. 값과 함께 '누구인지'도 기억하는 게 포인트예요.",
     "links": [
      {
       "kind": "lesson",
       "id": "algo_max",
       "label": "🧭 알고리즘: 최댓값 찾기"
      }
     ]
    }
   ],
   "preview": "민지: 평균 91.7 / 등급 A\n철수: 평균 74.3 / 등급 C\n영희: 평균 88.3 / 등급 B\n하늘: 평균 63.3 / 등급 F\n1등: 민지",
   "tasks": [
    {
     "id": "tp_grades_s",
     "title": "S 등급 추가하기",
     "desc": "평균 95점 이상이면 'S' 등급을 주도록 `grade_plus(avg)`를 만드세요. 나머지 기준(90 A / 80 B / 70 C / 그 외 F)은 원래와 같아요.",
     "starter": "def grade_plus(avg):\n    # 'S' 기준을 어디에 넣어야 할까요?\n    if avg >= 90:\n        return \"A\"\n    elif avg >= 80:\n        return \"B\"\n    elif avg >= 70:\n        return \"C\"\n    return \"F\"\n",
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
     "desc": "scores에서 **idx번째 과목**의 반 평균(소수 첫째 자리 반올림)을 돌려주는 `subject_average(scores, idx)`를 만드세요. 학생이 없으면 0을 돌려주세요.\n예: {\"a\": [90, 80], \"b\": [70, 60]}, 0 → 80.0",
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
    {
     "id": "tp_grades_rank",
     "title": "석차 목록 만들기",
     "desc": "평균이 높은 순서로 학생 이름을 정렬한 리스트를 돌려주는 `ranking(scores)`를 만드세요. 평균이 같으면 이름 오름차순이에요.\n아래 starter에 있는 average()를 활용하세요. (sorted의 key를 써도 좋아요)",
     "starter": "def average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 1)\n\n\ndef ranking(scores):\n    # 여기에 코드를 작성하세요\n    pass\n",
     "exp": 35,
     "examples": [
      {
       "call": "ranking({'민지': [90], '철수': [70], '영희': [85]})",
       "expected": "['민지', '영희', '철수']"
      },
      {
       "call": "ranking({'b': [80], 'a': [80], 'c': [90]})",
       "expected": "['c', 'a', 'b']"
      }
     ],
     "hidden_count": 2,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    }
   ],
   "explained": []
  }
 },
 {
  "method": "GET",
  "path": "/api/projects/proj_todo",
  "body": null,
  "status": 200,
  "data": {
   "id": "proj_todo",
   "title": "실행 취소가 되는 할 일 앱",
   "emoji": "✅",
   "theme": "life",
   "level": 2,
   "goal": "'add 할일', 'done 할일', 'undo' 명령을 처리하는 할 일 관리 프로그램. 실수로 지워도 undo로 되돌릴 수 있어요.",
   "uses": [
    "리스트",
    "스택",
    "문자열 나누기"
   ],
   "tasks_cleared": 0,
   "tasks_total": 2,
   "completed": false,
   "steps_done": [],
   "next_step": "brief",
   "last_at": "",
   "blueprint": {
    "data": [
     {
      "name": "tasks",
      "type": "리스트 [할일, ...]",
      "desc": "남은 할 일을 순서대로 담는다"
     },
     {
      "name": "history",
      "type": "스택 (리스트)",
      "desc": "바뀌기 직전 상태를 쌓아두고 undo 때 꺼낸다"
     }
    ],
    "functions": [
     {
      "name": "run_todo(commands)",
      "role": "명령 목록을 차례로 처리하고 최종 할 일 목록을 돌려준다",
      "io": "['add 운동', 'undo'] → []"
     }
    ],
    "flow": [
     "명령 한 줄 꺼내기",
     "명령어와 내용으로 나누기",
     "add/done이면 현재 상태를 스택에 저장 후 변경",
     "undo면 스택에서 직전 상태 꺼내기",
     "모든 명령 처리 후 목록 반환"
    ]
   },
   "code": "def run_todo(commands):\n    tasks = []\n    history = []                    # 스택: 바뀌기 직전 상태를 쌓아둔다\n    for line in commands:\n        cmd, _, arg = line.partition(\" \")\n        if cmd == \"add\":\n            history.append(tasks[:])\n            tasks.append(arg)\n        elif cmd == \"done\" and arg in tasks:\n            history.append(tasks[:])\n            tasks.remove(arg)\n        elif cmd == \"undo\" and history:\n            tasks = history.pop()\n    return tasks\n\n\ncommands = [\"add 운동하기\", \"add 파이썬 공부\", \"done 운동하기\",\n            \"add 장보기\", \"undo\", \"undo\"]\nfor i, t in enumerate(run_todo(commands), 1):\n    print(f\"{i}. {t}\")\n",
   "core": [
    {
     "title": "명령어 / 내용 나누기",
     "code": "cmd, _, arg = line.partition(\" \")",
     "explain": "첫 번째 공백을 기준으로 앞(명령어)과 뒤(내용)로 나눠요. split(maxsplit=1)로도 비슷하게 할 수 있어요.",
     "links": [
      {
       "kind": "vocab",
       "id": "split",
       "label": "📇 단어장: .split()"
      }
     ]
    },
    {
     "title": "바꾸기 전에 스냅샷 저장",
     "code": "history.append(tasks[:])",
     "explain": "tasks[:]는 복사본이에요. 복사하지 않고 tasks를 그대로 넣으면 나중에 같이 바뀌어서 되돌릴 수 없어요.",
     "links": [
      {
       "kind": "vocab",
       "id": "slice",
       "label": "📇 단어장: 슬라이싱 [a:b]"
      },
      {
       "kind": "lesson",
       "id": "ds_list",
       "label": "🧱 자료구조: 리스트 (배열)"
      }
     ]
    },
    {
     "title": "undo = 스택 pop",
     "code": "tasks = history.pop()",
     "explain": "가장 최근 변경을 먼저 되돌리는 LIFO. 스택이 비었으면 되돌릴 게 없으니 무시해요.",
     "links": [
      {
       "kind": "lesson",
       "id": "ds_stack",
       "label": "🧱 자료구조: 스택"
      },
      {
       "kind": "vocab",
       "id": "pop",
       "label": "📇 단어장: .pop()"
      }
     ]
    }
   ],
   "preview": "1. 운동하기\n2. 파이썬 공부",
   "tasks": [
    {
     "id": "tp_todo_parse",
     "title": "명령 해석기 튼튼하게 만들기",
     "desc": "사용자는 공백을 막 넣고 대문자도 섞어 써요. 문자열 line을 받아 `(명령어, 내용)` 튜플을 돌려주는 `parse_command(line)`을 만드세요.\n- 앞뒤 공백은 지우고, 명령어는 소문자로\n- 명령어 뒤 공백이 여러 칸이어도 내용만 깔끔하게 (내용 안쪽 공백은 유지)\n- 내용이 없으면 빈 문자열\n예: \"  ADD   공부 하기 \" → (\"add\", \"공부 하기\")",
     "starter": "def parse_command(line):\n    # 여기에 코드를 작성하세요\n    pass\n",
     "exp": 25,
     "examples": [
      {
       "call": "parse_command('  ADD   공부 하기 ')",
       "expected": "('add', '공부 하기')"
      },
      {
       "call": "parse_command('undo')",
       "expected": "('undo', '')"
      }
     ],
     "hidden_count": 2,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    },
    {
     "id": "tp_todo_clear",
     "title": "'clear' 명령 추가하기",
     "desc": "전체 코드의 run_todo를 바탕으로, 할 일을 모두 지우는 `clear` 명령을 지원하는 `run_todo_clear(commands)`를 만드세요.\n- clear도 undo로 되돌릴 수 있어야 해요\n- 할 일이 없을 때의 clear는 아무 일도 하지 않아요 (스택에도 쌓지 않음)",
     "starter": "def run_todo_clear(commands):\n    tasks = []\n    history = []\n    for line in commands:\n        cmd, _, arg = line.partition(\" \")\n        if cmd == \"add\":\n            history.append(tasks[:])\n            tasks.append(arg)\n        elif cmd == \"done\" and arg in tasks:\n            history.append(tasks[:])\n            tasks.remove(arg)\n        elif cmd == \"undo\" and history:\n            tasks = history.pop()\n        # 여기에 clear를 추가하세요\n    return tasks\n",
     "exp": 35,
     "examples": [
      {
       "call": "run_todo_clear(['add a', 'add b', 'clear'])",
       "expected": "[]"
      },
      {
       "call": "run_todo_clear(['add a', 'clear', 'undo'])",
       "expected": "['a']"
      }
     ],
     "hidden_count": 3,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    }
   ],
   "explained": []
  }
 },
 {
  "method": "GET",
  "path": "/api/projects/proj_cafe",
  "body": null,
  "status": 200,
  "data": {
   "id": "proj_cafe",
   "title": "카페 주문 대기열 시뮬레이터",
   "emoji": "☕",
   "theme": "shop",
   "level": 2,
   "goal": "손님 주문의 총액을 계산하고, 주문이 들어온 순서대로 만들 때 각 음료가 몇 분에 완성되는지 시뮬레이션하는 프로그램",
   "uses": [
    "딕셔너리",
    "큐 (deque)",
    "누적 합"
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
      "name": "menu",
      "type": "딕셔너리 {메뉴: 가격}",
      "desc": "메뉴 이름으로 가격 찾기"
     },
     {
      "name": "make_time",
      "type": "딕셔너리 {메뉴: 분}",
      "desc": "메뉴별 제조 시간"
     },
     {
      "name": "q",
      "type": "큐 (deque)",
      "desc": "결제한 순서대로 제조 대기"
     }
    ],
    "functions": [
     {
      "name": "order_total(items)",
      "role": "주문한 메뉴들의 총액",
      "io": "['아메리카노', '녹차'] → 6500"
     },
     {
      "name": "finish_times(orders)",
      "role": "큐에서 하나씩 꺼내 만들며 완성 시각 기록",
      "io": "['아메리카노', '카페라떼'] → [('아메리카노', 2), ('카페라떼', 5)]"
     }
    ],
    "flow": [
     "메뉴판·제조 시간 준비",
     "주문 총액 계산",
     "주문을 큐에 넣기",
     "큐에서 하나씩 꺼내 시계를 제조 시간만큼 진행",
     "완성 시각 출력"
    ]
   },
   "code": "from collections import deque\n\nmenu = {\"아메리카노\": 3000, \"카페라떼\": 4000, \"녹차\": 3500}\nmake_time = {\"아메리카노\": 2, \"카페라떼\": 3, \"녹차\": 2}   # 분\n\n\ndef order_total(items):\n    total = 0\n    for name in items:\n        total += menu[name]\n    return total\n\n\ndef finish_times(orders):\n    q = deque(orders)            # 결제한 순서대로 줄 서기\n    clock = 0\n    done = []\n    while q:\n        name = q.popleft()\n        clock += make_time[name]\n        done.append((name, clock))\n    return done\n\n\ncart = [\"아메리카노\", \"카페라떼\", \"녹차\"]\nprint(\"총액:\", order_total(cart), \"원\")\nfor name, t in finish_times(cart):\n    print(f\"{name} → {t}분에 완성\")\n",
   "core": [
    {
     "title": "메뉴판은 딕셔너리",
     "code": "total += menu[name]",
     "explain": "메뉴 이름으로 가격을 바로 꺼내요. 없는 메뉴면 KeyError가 나니 실제 서비스에서는 in이나 get으로 확인해요.",
     "links": [
      {
       "kind": "lesson",
       "id": "ds_dict",
       "label": "🧱 자료구조: 딕셔너리 (해시)"
      },
      {
       "kind": "vocab",
       "id": "get",
       "label": "📇 단어장: .get()"
      }
     ]
    },
    {
     "title": "먼저 온 주문 먼저",
     "code": "q = deque(orders)\nname = q.popleft()",
     "explain": "큐의 맨 앞에서 꺼내는 FIFO. 리스트의 pop(0)보다 deque의 popleft()가 빨라요.",
     "links": [
      {
       "kind": "lesson",
       "id": "ds_queue",
       "label": "🧱 자료구조: 큐"
      }
     ]
    },
    {
     "title": "시계 = 누적 합",
     "code": "clock += make_time[name]",
     "explain": "앞 주문이 끝나야 다음 주문을 시작하므로, 제조 시간을 차례로 더한 값이 완성 시각이에요.",
     "links": [
      {
       "kind": "lesson",
       "id": "algo_max",
       "label": "🧭 알고리즘: 최댓값 찾기"
      },
      {
       "kind": "vocab",
       "id": "while",
       "label": "📇 단어장: while"
      }
     ]
    }
   ],
   "preview": "총액: 10500 원\n아메리카노 → 2분에 완성\n카페라떼 → 5분에 완성\n녹차 → 7분에 완성",
   "tasks": [
    {
     "id": "tp_cafe_coupon",
     "title": "쿠폰 할인 계산기",
     "desc": "메뉴판 menu와 주문 목록 items를 받아 총액을 돌려주는 `total_with_coupon(menu, items)`를 만드세요.\n- 메뉴판에 없는 메뉴는 무시해요\n- 총액이 10000원 이상이면 1000원 할인해요",
     "starter": "def total_with_coupon(menu, items):\n    # 여기에 코드를 작성하세요\n    pass\n",
     "exp": 25,
     "examples": [
      {
       "call": "total_with_coupon({'A': 3000, 'B': 4000}, ['A', 'B', 'B'])",
       "expected": "10000"
      },
      {
       "call": "total_with_coupon({'A': 3000}, ['A'])",
       "expected": "3000"
      }
     ],
     "hidden_count": 3,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    },
    {
     "id": "tp_cafe_wait",
     "title": "대기 시간 계산하기",
     "desc": "주문별 제조 시간 목록 durations를 받아, 각 주문이 **만들기 시작할 때까지 기다린 시간** 목록을 돌려주는 `wait_times(durations)`를 만드세요.\n예: [2, 3, 2] → [0, 2, 5] (첫 주문은 바로 시작, 두 번째는 2분 대기, 세 번째는 2+3분 대기)",
     "starter": "def wait_times(durations):\n    # 여기에 코드를 작성하세요\n    pass\n",
     "exp": 25,
     "examples": [
      {
       "call": "wait_times([2, 3, 2])",
       "expected": "[0, 2, 5]"
      },
      {
       "call": "wait_times([5])",
       "expected": "[0]"
      }
     ],
     "hidden_count": 2,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    },
    {
     "id": "tp_cafe_two",
     "title": "바리스타 두 명으로 늘리기",
     "desc": "바리스타가 두 명이 되었어요. 주문은 들어온 순서대로, **먼저 손이 비는 바리스타**가 맡아요(동시에 비면 1번 바리스타). 각 주문의 완성 시각 목록을 돌려주는 `two_baristas(durations)`를 만드세요.\n예: [2, 3, 2] → [2, 3, 4] (세 번째 주문은 2분에 손이 빈 1번이 맡아 4분에 완성)",
     "starter": "def two_baristas(durations):\n    free = [0, 0]     # 각 바리스타의 손이 비는 시각\n    result = []\n    # 여기에 코드를 작성하세요\n    return result\n",
     "exp": 40,
     "examples": [
      {
       "call": "two_baristas([2, 3, 2])",
       "expected": "[2, 3, 4]"
      },
      {
       "call": "two_baristas([4, 1, 1, 1])",
       "expected": "[4, 1, 2, 3]"
      }
     ],
     "hidden_count": 2,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    }
   ],
   "explained": []
  }
 },
 {
  "method": "GET",
  "path": "/api/projects/proj_maze",
  "body": null,
  "status": 200,
  "data": {
   "id": "proj_maze",
   "title": "미로 최단 거리 내비게이션",
   "emoji": "🧭",
   "theme": "game",
   "level": 3,
   "goal": "벽(#)과 길(.)로 된 미로에서 S(출발)부터 E(출구)까지 가장 짧은 거리를 찾는 프로그램",
   "uses": [
    "2차원 리스트",
    "큐 (BFS)",
    "집합 (방문 기록)"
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
      "name": "maze",
      "type": "문자열 리스트 (2차원 격자)",
      "desc": "grid[행][열]로 칸을 읽는다"
     },
     {
      "name": "q",
      "type": "큐 (deque)",
      "desc": "(행, 열, 걸음 수)를 가까운 순서대로"
     },
     {
      "name": "visited",
      "type": "집합 {(행, 열)}",
      "desc": "이미 간 칸 기록"
     }
    ],
    "functions": [
     {
      "name": "find(grid, ch)",
      "role": "문자의 위치 찾기",
      "io": "maze, 'S' → (0, 0)"
     },
     {
      "name": "shortest_path(grid)",
      "role": "BFS로 S→E 최단 걸음 수 (없으면 -1)",
      "io": "maze → 10"
     }
    ],
    "flow": [
     "S·E 위치 찾기",
     "S를 큐에 넣고 방문 표시",
     "큐에서 칸을 꺼내 E인지 확인",
     "상하좌우의 갈 수 있는 칸을 걸음+1로 큐에 넣기",
     "큐가 비면 길 없음(-1)"
    ]
   },
   "code": "from collections import deque\n\nmaze = [\n    \"S.#....\",\n    \".##.##.\",\n    \"...#..E\",\n    \".#...#.\",\n]\n\n\ndef find(grid, ch):\n    for r, row in enumerate(grid):\n        c = row.find(ch)\n        if c != -1:\n            return (r, c)\n    return None\n\n\ndef shortest_path(grid):\n    start, goal = find(grid, \"S\"), find(grid, \"E\")\n    q = deque([(start[0], start[1], 0)])\n    visited = {start}\n    while q:\n        r, c, dist = q.popleft()\n        if (r, c) == goal:\n            return dist\n        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:\n            nr, nc = r + dr, c + dc\n            if (0 <= nr < len(grid) and 0 <= nc < len(grid[0])\n                    and grid[nr][nc] != \"#\" and (nr, nc) not in visited):\n                visited.add((nr, nc))\n                q.append((nr, nc, dist + 1))\n    return -1\n\n\nprint(\"최단 거리:\", shortest_path(maze), \"칸\")\n",
   "core": [
    {
     "title": "격자 = 문자열의 리스트",
     "code": "grid[nr][nc] != \"#\"",
     "explain": "grid[행]은 한 줄(문자열), grid[행][열]은 한 칸이에요. 범위를 벗어나지 않는지 먼저 확인해야 IndexError가 안 나요.",
     "links": [
      {
       "kind": "vocab",
       "id": "list_index",
       "label": "📇 단어장: 리스트[인덱스]"
      },
      {
       "kind": "lesson",
       "id": "ds_list",
       "label": "🧱 자료구조: 리스트 (배열)"
      }
     ]
    },
    {
     "title": "가까운 칸부터 = 큐",
     "code": "r, c, dist = q.popleft()\n...\nq.append((nr, nc, dist + 1))",
     "explain": "먼저 발견한 칸을 먼저 꺼내므로 거리 0, 1, 2… 순서로 퍼져나가요. 그래서 E를 처음 꺼낸 순간이 최단 거리예요.",
     "links": [
      {
       "kind": "lesson",
       "id": "ds_queue",
       "label": "🧱 자료구조: 큐"
      }
     ]
    },
    {
     "title": "다시 가지 않기 = 집합",
     "code": "visited.add((nr, nc))",
     "explain": "큐에 넣을 때 방문 표시를 해야 같은 칸이 여러 번 들어가지 않아요. 좌표 튜플을 집합에 담아요.",
     "links": [
      {
       "kind": "lesson",
       "id": "ds_set",
       "label": "🧱 자료구조: 집합"
      }
     ]
    }
   ],
   "preview": "최단 거리: 10 칸",
   "tasks": [
    {
     "id": "tp_maze_open",
     "title": "갈 수 있는 칸 세기",
     "desc": "격자 grid(문자열 리스트)를 받아 벽('#')이 아닌 칸의 개수를 돌려주는 `count_open(grid)`를 만드세요.",
     "starter": "def count_open(grid):\n    # 여기에 코드를 작성하세요\n    pass\n",
     "exp": 20,
     "examples": [
      {
       "call": "count_open(['S.#', '..E'])",
       "expected": "5"
      },
      {
       "call": "count_open(['#'])",
       "expected": "0"
      }
     ],
     "hidden_count": 2,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    },
    {
     "id": "tp_maze_reach",
     "title": "도달 가능한 칸 세기",
     "desc": "S에서 출발해 상하좌우로 이동할 때 **도달할 수 있는 칸의 개수**(S 포함)를 돌려주는 `reachable_count(grid)`를 만드세요.\n전체 코드의 BFS를 활용하되, E에서 멈추지 말고 끝까지 퍼져나가세요.",
     "starter": "from collections import deque\n\n\ndef reachable_count(grid):\n    for r, row in enumerate(grid):\n        if 'S' in row:\n            start = (r, row.index('S'))\n    # 여기에 BFS를 작성하세요\n",
     "exp": 35,
     "examples": [
      {
       "call": "reachable_count(['S.#', '#.E'])",
       "expected": "4"
      },
      {
       "call": "reachable_count(['S#E'])",
       "expected": "1"
      }
     ],
     "hidden_count": 2,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    },
    {
     "id": "tp_maze_far",
     "title": "가장 먼 칸까지의 거리",
     "desc": "S에서 도달할 수 있는 칸 중 **가장 먼 칸까지의 최단 거리**를 돌려주는 `farthest(grid)`를 만드세요. (S만 있으면 0)\n예: ['S..', '#.#'] → 2",
     "starter": "from collections import deque\n\n\ndef farthest(grid):\n    for r, row in enumerate(grid):\n        if 'S' in row:\n            start = (r, row.index('S'))\n    # 여기에 코드를 작성하세요\n",
     "exp": 40,
     "examples": [
      {
       "call": "farthest(['S..', '#.#'])",
       "expected": "2"
      },
      {
       "call": "farthest(['S'])",
       "expected": "0"
      }
     ],
     "hidden_count": 2,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    }
   ],
   "explained": []
  }
 },
 {
  "method": "POST",
  "path": "/api/projects/generate",
  "body": {
   "theme": "any",
   "level": 0
  },
  "status": 200,
  "data": {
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
     "문자열 나누기"
    ],
    "tasks_cleared": 0,
    "tasks_total": 2,
    "completed": false,
    "steps_done": [],
    "next_step": "brief",
    "last_at": ""
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/projects/proj_grades/step",
  "body": {
   "step": "brief"
  },
  "status": 200,
  "data": {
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
     "최댓값 찾기",
     "조건문"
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
 },
 {
  "method": "GET",
  "path": "/api/projects/proj_grades",
  "body": null,
  "status": 200,
  "data": {
   "id": "proj_grades",
   "title": "우리 반 성적 리포트",
   "emoji": "📊",
   "theme": "school",
   "level": 1,
   "goal": "학생별 과목 점수를 받아 평균과 등급을 계산하고, 1등 학생을 알려주는 리포트 프로그램",
   "uses": [
    "딕셔너리",
    "리스트",
    "최댓값 찾기",
    "조건문"
   ],
   "tasks_cleared": 0,
   "tasks_total": 3,
   "completed": false,
   "steps_done": [
    "brief"
   ],
   "next_step": "blueprint",
   "last_at": "2026-12-05T19:41:44",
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
     {
      "name": "top_student(scores)",
      "role": "평균이 가장 높은 학생 찾기",
      "io": "scores → '민지'"
     },
     {
      "name": "report(scores)",
      "role": "모든 결과를 화면에 출력",
      "io": "scores → (출력)"
     }
    ],
    "flow": [
     "점수 데이터 준비",
     "학생마다 평균 계산",
     "평균으로 등급 매기기",
     "최댓값 찾기로 1등 고르기",
     "리포트 출력"
    ]
   },
   "code": "scores = {\n    \"민지\": [92, 88, 95],\n    \"철수\": [75, 80, 68],\n    \"영희\": [85, 91, 89],\n    \"하늘\": [60, 72, 58],\n}\n\n\ndef average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 1)\n\n\ndef grade(avg):\n    if avg >= 90:\n        return \"A\"\n    elif avg >= 80:\n        return \"B\"\n    elif avg >= 70:\n        return \"C\"\n    return \"F\"\n\n\ndef top_student(scores):\n    best_name, best_avg = None, -1\n    for name, nums in scores.items():\n        avg = average(nums)\n        if avg > best_avg:\n            best_name, best_avg = name, avg\n    return best_name\n\n\ndef report(scores):\n    for name, nums in scores.items():\n        avg = average(nums)\n        print(f\"{name}: 평균 {avg} / 등급 {grade(avg)}\")\n    print(f\"1등: {top_student(scores)}\")\n\n\nreport(scores)\n",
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
    {
     "title": "위에서부터 첫 번째 참인 조건",
     "code": "if avg >= 90: ... elif avg >= 80: ...",
     "explain": "큰 기준부터 검사해야 해요. 순서를 거꾸로 쓰면 95점도 'C'가 될 수 있어요.",
     "links": [
      {
       "kind": "vocab",
       "id": "if",
       "label": "📇 단어장: if / elif / else"
      }
     ]
    },
    {
     "title": "1등 = 최댓값 찾기",
     "code": "if avg > best_avg:\n    best_name, best_avg = name, avg",
     "explain": "지금까지의 최고 기록을 기억하면서 한 명씩 비교해요. 값과 함께 '누구인지'도 기억하는 게 포인트예요.",
     "links": [
      {
       "kind": "lesson",
       "id": "algo_max",
       "label": "🧭 알고리즘: 최댓값 찾기"
      }
     ]
    }
   ],
   "preview": "민지: 평균 91.7 / 등급 A\n철수: 평균 74.3 / 등급 C\n영희: 평균 88.3 / 등급 B\n하늘: 평균 63.3 / 등급 F\n1등: 민지",
   "tasks": [
    {
     "id": "tp_grades_s",
     "title": "S 등급 추가하기",
     "desc": "평균 95점 이상이면 'S' 등급을 주도록 `grade_plus(avg)`를 만드세요. 나머지 기준(90 A / 80 B / 70 C / 그 외 F)은 원래와 같아요.",
     "starter": "def grade_plus(avg):\n    # 'S' 기준을 어디에 넣어야 할까요?\n    if avg >= 90:\n        return \"A\"\n    elif avg >= 80:\n        return \"B\"\n    elif avg >= 70:\n        return \"C\"\n    return \"F\"\n",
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
     "desc": "scores에서 **idx번째 과목**의 반 평균(소수 첫째 자리 반올림)을 돌려주는 `subject_average(scores, idx)`를 만드세요. 학생이 없으면 0을 돌려주세요.\n예: {\"a\": [90, 80], \"b\": [70, 60]}, 0 → 80.0",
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
    {
     "id": "tp_grades_rank",
     "title": "석차 목록 만들기",
     "desc": "평균이 높은 순서로 학생 이름을 정렬한 리스트를 돌려주는 `ranking(scores)`를 만드세요. 평균이 같으면 이름 오름차순이에요.\n아래 starter에 있는 average()를 활용하세요. (sorted의 key를 써도 좋아요)",
     "starter": "def average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 1)\n\n\ndef ranking(scores):\n    # 여기에 코드를 작성하세요\n    pass\n",
     "exp": 35,
     "examples": [
      {
       "call": "ranking({'민지': [90], '철수': [70], '영희': [85]})",
       "expected": "['민지', '영희', '철수']"
      },
      {
       "call": "ranking({'b': [80], 'a': [80], 'c': [90]})",
       "expected": "['c', 'a', 'b']"
      }
     ],
     "hidden_count": 2,
     "hint_count": 2,
     "rules": [],
     "cleared": false
    }
   ],
   "explained": []
  }
 },
 {
  "method": "POST",
  "path": "/api/projects/proj_grades/explain",
  "body": {
   "func": "average",
   "text": "프로그램을 시작하는 함수"
  },
  "status": 200,
  "data": {
   "score": 20,
   "passed": false,
   "covered": [],
   "missing": [
    "무슨 일을 하는지 (역할)",
    "무엇을 받는지 (입력)",
    "무엇을 돌려주는지 (결과)"
   ],
   "tips": [
    "이 함수의 핵심 일을 한 문장으로 말해보세요. 힌트 단어: 점수, 목록, 평균",
    "'nums'를 받아서 ~한다처럼 입력을 말해보세요.",
    "마지막에 무엇을 돌려주는지(return) 꼭 말해보세요."
   ],
   "model_answer": "average(nums)는 점수 목록의 평균 (소수 첫째 자리). 예를 들어 [92, 88, 95] → 91.7.",
   "engine": "rule",
   "first_clear": false,
   "rewards": {},
   "new_badges": [],
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": false,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/projects/proj_grades/final",
  "body": null,
  "status": 200,
  "data": {
   "code": "# ===== 코드깡 · 📊 우리 반 성적 리포트 완성본 =====\n# ① 원래 프로젝트\nscores = {\n    \"민지\": [92, 88, 95],\n    \"철수\": [75, 80, 68],\n    \"영희\": [85, 91, 89],\n    \"하늘\": [60, 72, 58],\n}\n\n\ndef average(nums):\n    if not nums:\n        return 0\n    return round(sum(nums) / len(nums), 1)\n\n\ndef grade(avg):\n    if avg >= 90:\n        return \"A\"\n    elif avg >= 80:\n        return \"B\"\n    elif avg >= 70:\n        return \"C\"\n    return \"F\"\n\n\ndef top_student(scores):\n    best_name, best_avg = None, -1\n    for name, nums in scores.items():\n        avg = average(nums)\n        if avg > best_avg:\n            best_name, best_avg = name, avg\n    return best_name\n\n\ndef report(scores):\n    for name, nums in scores.items():\n        avg = average(nums)\n        print(f\"{name}: 평균 {avg} / 등급 {grade(avg)}\")\n    print(f\"1등: {top_student(scores)}\")\n\n\nreport(scores)\n\n",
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
    {
     "task_id": "tp_grades_rank",
     "no": 3,
     "title": "석차 목록 만들기",
     "included": false
    }
   ],
   "included": 0,
   "total": 3,
   "all_done": false,
   "title": "우리 반 성적 리포트",
   "emoji": "📊"
  }
 },
 {
  "method": "GET",
  "path": "/api/placement",
  "body": null,
  "status": 200,
  "data": {
   "questions": [
    {
     "idx": 0,
     "level": "하",
     "question": "다음 코드의 출력은?",
     "code": "print(len([3, 1, 4, 1]))",
     "options": [
      "3",
      "4",
      "5",
      "오류"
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
      "크다 작다",
      "아무것도 안 나온다"
     ]
    },
    {
     "idx": 2,
     "level": "하",
     "question": "nums = [10, 20, 30] 에서 30을 꺼내는 코드는?",
     "code": "",
     "options": [
      "nums[3]",
      "nums[2]",
      "nums(2)",
      "nums.30"
     ]
    },
    {
     "idx": 3,
     "level": "중",
     "question": "다음 코드의 출력은?",
     "code": "total = 0\nfor i in range(1, 4):\n    total += i\nprint(total)",
     "options": [
      "3",
      "6",
      "10",
      "오류"
     ]
    },
    {
     "idx": 4,
     "level": "중",
     "question": "'이름으로 전화번호를 바로 찾기'에 가장 알맞은 자료구조는?",
     "code": "",
     "options": [
      "리스트",
      "딕셔너리",
      "큐",
      "문자열"
     ]
    },
    {
     "idx": 5,
     "level": "중",
     "question": "다음 코드의 출력은?",
     "code": "def f(a, b=2):\n    return a * b\n\nprint(f(3))",
     "options": [
      "3",
      "5",
      "6",
      "오류"
     ]
    },
    {
     "idx": 6,
     "level": "상",
     "question": "정렬된 데이터 1,000개에서 이진 탐색으로 찾을 때 최대 비교 횟수는 대략?",
     "code": "",
     "options": [
      "10번",
      "100번",
      "500번",
      "1,000번"
     ]
    },
    {
     "idx": 7,
     "level": "상",
     "question": "다음 코드의 출력은?",
     "code": "def fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\n\nprint(fact(4))",
     "options": [
      "4",
      "10",
      "24",
      "무한 반복"
     ]
    },
    {
     "idx": 8,
     "level": "상",
     "question": "다음 코드의 출력은?",
     "code": "from collections import deque\nq = deque([1, 2])\nq.append(3)\nq.popleft()\nprint(list(q))",
     "options": [
      "[1, 2]",
      "[2, 3]",
      "[1, 3]",
      "[3]"
     ]
    }
   ],
   "experience": [
    "코딩은 처음이에요",
    "조금 따라 해봤어요",
    "혼자 작은 프로그램을 만들 수 있어요"
   ],
   "done": false
  }
 },
 {
  "method": "POST",
  "path": "/api/placement",
  "body": {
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
  },
  "status": 200,
  "data": {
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
    {
     "idx": 2,
     "ok": false,
     "answer": 1,
     "picked": 0
    },
    {
     "idx": 3,
     "ok": false,
     "answer": 1,
     "picked": 0
    },
    {
     "idx": 4,
     "ok": false,
     "answer": 1,
     "picked": 0
    },
    {
     "idx": 5,
     "ok": false,
     "answer": 2,
     "picked": 0
    },
    {
     "idx": 6,
     "ok": true,
     "answer": 0,
     "picked": 0
    },
    {
     "idx": 7,
     "ok": false,
     "answer": 2,
     "picked": 0
    },
    {
     "idx": 8,
     "ok": false,
     "answer": 1,
     "picked": 0
    }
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
      "힌트권을 아끼지 말고 과제 끝까지 통과해보기",
      "'하' 난이도 가상 프로젝트로 전체 그림 맛보기"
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
     {
      "title": "깡교수님에게 말로 설명하기",
      "desc": "배운 개념을 말로 설명해보면 진짜 아는지 바로 드러나요.",
      "open": {
       "tab": "tab-nav-coach",
       "coach_tab": "speech"
      }
     },
     {
      "title": "내 수준(하) 프로젝트: 📊 우리 반 성적 리포트",
      "desc": "과제를 통과할수록 코드 점수가 오르고, 어려운 프로젝트일수록 점수 반영이 커요.",
      "open": {
       "kind": "project",
       "id": "proj_grades"
      }
     }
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
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
    "quest_done": false,
    "quest_claimed": false,
    "solved_count": 0,
    "solved_task_ids": [],
    "vocab_mastered": 0,
    "daily_done_today": false,
    "is_admin": true,
    "skill_level": 1,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": true,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/coach/recommend",
  "body": null,
  "status": 200,
  "data": {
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
     "힌트권을 아끼지 말고 과제 끝까지 통과해보기",
     "'하' 난이도 가상 프로젝트로 전체 그림 맛보기"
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
    {
     "title": "깡교수님에게 말로 설명하기",
     "desc": "배운 개념을 말로 설명해보면 진짜 아는지 바로 드러나요.",
     "open": {
      "tab": "tab-nav-coach",
      "coach_tab": "speech"
     }
    },
    {
     "title": "내 수준(하) 프로젝트: 📊 우리 반 성적 리포트",
     "desc": "과제를 통과할수록 코드 점수가 오르고, 어려운 프로젝트일수록 점수 반영이 커요.",
     "open": {
      "kind": "project",
      "id": "proj_grades"
     }
    }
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
 },
 {
  "method": "GET",
  "path": "/api/speech/topics",
  "body": null,
  "status": 200,
  "data": {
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
      "입구가 한 곳 (맨 위)",
      "실생활·프로그램 예시"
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
      "파이썬 도구 deque",
      "실생활·프로그램 예시"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_dict",
     "title": "딕셔너리",
     "level": "하",
     "level_num": 1,
     "prompt": "딕셔너리가 무엇이고 리스트보다 좋은 점이 무엇인지 말해보세요.",
     "kind": "concept",
     "checklist": [
      "키와 값의 쌍",
      "키로 바로 찾는다",
      "중괄호·꺼내는 방법",
      "실생활·프로그램 예시"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_return",
     "title": "print와 return의 차이",
     "level": "하",
     "level_num": 1,
     "prompt": "함수에서 print와 return이 어떻게 다른지 말해보세요.",
     "kind": "concept",
     "checklist": [
      "print는 화면에 보여주기만",
      "return은 값을 돌려준다",
      "return 값은 다시 쓸 수 있다",
      "return을 만나면 함수가 끝난다"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_binary",
     "title": "이진 탐색",
     "level": "중",
     "level_num": 2,
     "prompt": "이진 탐색이 어떻게 동작하고 왜 빠른지 말해보세요.",
     "kind": "concept",
     "checklist": [
      "정렬된 데이터가 필요",
      "가운데와 비교",
      "범위를 반으로 줄인다",
      "시간 복잡도 O(log n)"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_recursion",
     "title": "재귀",
     "level": "상",
     "level_num": 3,
     "prompt": "재귀 함수가 무엇이고 꼭 필요한 것이 무엇인지 말해보세요.",
     "kind": "concept",
     "checklist": [
      "함수가 자기 자신을 부른다",
      "멈추는 조건 (base case)",
      "문제를 더 작게 만든다",
      "호출 스택에 쌓인다"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_bfs",
     "title": "너비 우선 탐색 (BFS)",
     "level": "상",
     "level_num": 3,
     "prompt": "BFS로 미로의 최단 거리를 찾는 방법을 말해보세요.",
     "kind": "concept",
     "checklist": [
      "가까운 곳부터 퍼져나간다",
      "큐를 쓴다",
      "방문 기록",
      "걸음 수 = 최단 거리"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_proj_grades",
     "title": "📊 우리 반 성적 리포트 설명하기",
     "level": "하",
     "level_num": 1,
     "prompt": "의뢰인에게 내 프로그램을 소개하듯, 어떤 데이터를 어떤 그릇에 담았고 함수마다 무슨 일을 하는지 말해보세요.",
     "kind": "project",
     "checklist": [
      "scores : 딕셔너리 {이름: [점수, ...]}",
      "average(nums) 의 역할",
      "grade(avg) 의 역할",
      "top_student(scores) 의 역할",
      "report(scores) 의 역할",
      "프로그램의 목적"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_proj_todo",
     "title": "✅ 실행 취소가 되는 할 일 앱 설명하기",
     "level": "중",
     "level_num": 2,
     "prompt": "의뢰인에게 내 프로그램을 소개하듯, 어떤 데이터를 어떤 그릇에 담았고 함수마다 무슨 일을 하는지 말해보세요.",
     "kind": "project",
     "checklist": [
      "tasks : 리스트 [할일, ...]",
      "history : 스택 (리스트)",
      "run_todo(commands) 의 역할",
      "프로그램의 목적"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_proj_cafe",
     "title": "☕ 카페 주문 대기열 시뮬레이터 설명하기",
     "level": "중",
     "level_num": 2,
     "prompt": "의뢰인에게 내 프로그램을 소개하듯, 어떤 데이터를 어떤 그릇에 담았고 함수마다 무슨 일을 하는지 말해보세요.",
     "kind": "project",
     "checklist": [
      "menu : 딕셔너리 {메뉴: 가격}",
      "make_time : 딕셔너리 {메뉴: 분}",
      "q : 큐 (deque)",
      "order_total(items) 의 역할",
      "finish_times(orders) 의 역할",
      "프로그램의 목적"
     ],
     "best": null,
     "tries": 0
    },
    {
     "id": "sp_proj_maze",
     "title": "🧭 미로 최단 거리 내비게이션 설명하기",
     "level": "상",
     "level_num": 3,
     "prompt": "의뢰인에게 내 프로그램을 소개하듯, 어떤 데이터를 어떤 그릇에 담았고 함수마다 무슨 일을 하는지 말해보세요.",
     "kind": "project",
     "checklist": [
      "maze : 문자열 리스트 (2차원 격자)",
      "q : 큐 (deque)",
      "visited : 집합 {(행, 열)}",
      "find(grid, ch) 의 역할",
      "shortest_path(grid) 의 역할",
      "프로그램의 목적"
     ],
     "best": null,
     "tries": 0
    }
   ],
   "average": null,
   "engine": "rule"
  }
 },
 {
  "method": "POST",
  "path": "/api/speech/evaluate",
  "body": {
   "topic_id": "sp_stack",
   "transcript": "리스트는 여러 값을 순서대로 담는 자료구조입니다. 인덱스로 접근할 수 있어요.",
   "duration_sec": 30
  },
  "status": 200,
  "data": {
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
    "'입구가 한 곳 (맨 위)' 이야기가 빠졌어요.",
    "'예를 들어 ~처럼' 실생활이나 프로그램 예시를 하나 넣어보세요.",
    "'~할 때 써요'처럼 언제 쓰는지까지 말하면 설계 감각이 보여요.",
    "설명이 너무 짧아요. 정의 → 동작 방식 → 예시 순서로 세 문장 이상 말해보세요."
   ],
   "covered": [],
   "missing": [
    "나중에 넣은 것이 먼저 나온다 (LIFO)",
    "넣기 / 꺼내기 동작",
    "입구가 한 곳 (맨 위)",
    "실생활·프로그램 예시"
   ],
   "words": 10,
   "wpm": 20,
   "model_answer": "스택은 나중에 넣은 것이 먼저 나오는 LIFO 구조예요. 입구가 맨 위 한 곳뿐이라 append로 쌓고 pop으로 맨 위를 꺼내요. 브라우저 뒤로 가기나 실행 취소처럼 '가장 최근 것부터' 되돌릴 때 써요.",
   "engine": "rule",
   "best_before": null,
   "rewards": {},
   "new_badges": [],
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
    "quest_done": false,
    "quest_claimed": false,
    "solved_count": 0,
    "solved_task_ids": [],
    "vocab_mastered": 0,
    "daily_done_today": false,
    "is_admin": true,
    "skill_level": 1,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": true,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "GET",
  "path": "/api/daily",
  "body": null,
  "status": 200,
  "data": {
   "date": "2026-12-05",
   "items": [
    {
     "idx": 0,
     "ref": "vocab:return",
     "question": "다음 뜻에 맞는 것은? — \"함수의 결과값을 돌려준다\"",
     "options": [
      "in",
      "return",
      "if / elif / else",
      "while"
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
      "[1, 2]",
      "[2, 3]"
     ],
     "title": "자료구조 · 스택",
     "code": "",
     "open": {
      "kind": "lesson",
      "id": "ds_stack"
     },
     "result": null
    },
    {
     "idx": 2,
     "ref": "design:design_wordquiz:3",
     "question": "출제 순서를 섞으려면 단어들을 어떤 형태로 꺼내 섞을까요?",
     "options": [
      "딕셔너리 그대로 섞기",
      "집합으로 바꿔서 섞기",
      "리스트로 만들어서 섞기",
      "스택에 넣어서 섞기"
     ],
     "title": "설계 · 출근길 단어 퀴즈 앱",
     "code": "",
     "open": {
      "kind": "design",
      "id": "design_wordquiz"
     },
     "result": null
    }
   ],
   "reward": {
    "exp": 30,
    "coins": 20,
    "hint": 1
   },
   "completed": false
  }
 },
 {
  "method": "POST",
  "path": "/api/daily/answer",
  "body": {
   "idx": 0,
   "choice": 0
  },
  "status": 200,
  "data": {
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
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
    "quest_done": false,
    "quest_claimed": false,
    "solved_count": 0,
    "solved_task_ids": [],
    "vocab_mastered": 0,
    "daily_done_today": false,
    "is_admin": true,
    "skill_level": 1,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": true,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/mentor",
  "body": {
   "event": "ask",
   "pane": "home",
   "question": "리스트가 뭐야?"
  },
  "status": 200,
  "data": {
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
 },
 {
  "method": "POST",
  "path": "/api/quests/claim",
  "body": null,
  "status": 400,
  "data": {
   "detail": "오늘의 퀘스트를 모두 완료해야 상자를 열 수 있어요."
  }
 },
 {
  "method": "GET",
  "path": "/api/room",
  "body": null,
  "status": 200,
  "data": {
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 102,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
    "quest_done": false,
    "quest_claimed": false,
    "solved_count": 0,
    "solved_task_ids": [],
    "vocab_mastered": 0,
    "daily_done_today": false,
    "is_admin": true,
    "skill_level": 1,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": true,
    "created_at": "2026-12-05T19:41:43"
   },
   "quests": {
    "date": "2026-12-05",
    "quests": [
     {
      "id": "attend",
      "title": "출석체크 하기",
      "progress": 1,
      "target": 1,
      "done": true
     },
     {
      "id": "daily",
      "title": "하루 3제 완주하기",
      "progress": 0,
      "target": 1,
      "done": false
     },
     {
      "id": "design",
      "title": "설계 시뮬레이션 1번 채점받기",
      "progress": 1,
      "target": 1,
      "done": true
     }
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
 },
 {
  "method": "POST",
  "path": "/api/shop/buy",
  "body": {
   "item_id": "fifty"
  },
  "status": 200,
  "data": {
   "success": true,
   "message": "✂️ [반반 선택권] 구매 완료!",
   "rewards": {},
   "new_badges": [],
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 77,
    "consumables": {
     "hint": 4,
     "fifty": 1,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
    "quest_done": false,
    "quest_claimed": false,
    "solved_count": 0,
    "solved_task_ids": [],
    "vocab_mastered": 0,
    "daily_done_today": false,
    "is_admin": true,
    "skill_level": 1,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": true,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/items/use",
  "body": {
   "item": "fifty",
   "stage_id": "lesson:algo_max:0"
  },
  "status": 200,
  "data": {
   "success": true,
   "item": "fifty",
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 77,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
    "quest_done": false,
    "quest_claimed": false,
    "solved_count": 0,
    "solved_task_ids": [],
    "vocab_mastered": 0,
    "daily_done_today": false,
    "is_admin": true,
    "skill_level": 1,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": true,
    "created_at": "2026-12-05T19:41:43"
   },
   "removed_options": [
    0,
    2
   ]
  }
 },
 {
  "method": "POST",
  "path": "/api/user/title",
  "body": {
   "title_id": ""
  },
  "status": 200,
  "data": {
   "id": 1,
   "username": "demo",
   "nickname": "데모학생",
   "avatar_url": "",
   "exp": 30,
   "level": 1,
   "tier_name": "새싹 탐험가 (Lv.1)",
   "tier_level": 1,
   "curr_level_exp": 0,
   "next_level_exp": 100,
   "streak": 1,
   "streak_freezes": 0,
   "streak_lost": 0,
   "total_attendance": 1,
   "coins": 77,
   "consumables": {
    "hint": 4,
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
   "badges": [
    "comeback"
   ],
   "title": null,
   "attended_today": true,
   "quest_done": false,
   "quest_claimed": false,
   "solved_count": 0,
   "solved_task_ids": [],
   "vocab_mastered": 0,
   "daily_done_today": false,
   "is_admin": true,
   "skill_level": 1,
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
     "attended": true,
     "is_today": true,
     "future": false
    }
   ],
   "placement_done": true,
   "created_at": "2026-12-05T19:41:43"
  }
 },
 {
  "method": "POST",
  "path": "/api/user/equip",
  "body": {
   "category": "hat",
   "item_id": "hat_cap"
  },
  "status": 200,
  "data": {
   "success": true,
   "message": "장착 완료!",
   "rewards": {},
   "new_badges": [],
   "user": {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "avatar_url": "",
    "exp": 30,
    "level": 1,
    "tier_name": "새싹 탐험가 (Lv.1)",
    "tier_level": 1,
    "curr_level_exp": 0,
    "next_level_exp": 100,
    "streak": 1,
    "streak_freezes": 0,
    "streak_lost": 0,
    "total_attendance": 1,
    "coins": 77,
    "consumables": {
     "hint": 4,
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
    "badges": [
     "comeback"
    ],
    "title": null,
    "attended_today": true,
    "quest_done": false,
    "quest_claimed": false,
    "solved_count": 0,
    "solved_task_ids": [],
    "vocab_mastered": 0,
    "daily_done_today": false,
    "is_admin": true,
    "skill_level": 1,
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
      "attended": true,
      "is_today": true,
      "future": false
     }
    ],
    "placement_done": true,
    "created_at": "2026-12-05T19:41:43"
   }
  }
 },
 {
  "method": "POST",
  "path": "/api/user/buddy",
  "body": {
   "color": "mint"
  },
  "status": 200,
  "data": {
   "id": 1,
   "username": "demo",
   "nickname": "데모학생",
   "avatar_url": "",
   "exp": 30,
   "level": 1,
   "tier_name": "새싹 탐험가 (Lv.1)",
   "tier_level": 1,
   "curr_level_exp": 0,
   "next_level_exp": 100,
   "streak": 1,
   "streak_freezes": 0,
   "streak_lost": 0,
   "total_attendance": 1,
   "coins": 77,
   "consumables": {
    "hint": 4,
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
   "badges": [
    "comeback"
   ],
   "title": null,
   "attended_today": true,
   "quest_done": false,
   "quest_claimed": false,
   "solved_count": 0,
   "solved_task_ids": [],
   "vocab_mastered": 0,
   "daily_done_today": false,
   "is_admin": true,
   "skill_level": 1,
   "buddy_color": "mint",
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
     "attended": true,
     "is_today": true,
     "future": false
    }
   ],
   "placement_done": true,
   "created_at": "2026-12-05T19:41:43"
  }
 },
 {
  "method": "POST",
  "path": "/api/user/profile",
  "body": {
   "nickname": "데모학생"
  },
  "status": 200,
  "data": {
   "id": 1,
   "username": "demo",
   "nickname": "데모학생",
   "avatar_url": "",
   "exp": 30,
   "level": 1,
   "tier_name": "새싹 탐험가 (Lv.1)",
   "tier_level": 1,
   "curr_level_exp": 0,
   "next_level_exp": 100,
   "streak": 1,
   "streak_freezes": 0,
   "streak_lost": 0,
   "total_attendance": 1,
   "coins": 77,
   "consumables": {
    "hint": 4,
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
   "badges": [
    "comeback"
   ],
   "title": null,
   "attended_today": true,
   "quest_done": false,
   "quest_claimed": false,
   "solved_count": 0,
   "solved_task_ids": [],
   "vocab_mastered": 0,
   "daily_done_today": false,
   "is_admin": true,
   "skill_level": 1,
   "buddy_color": "mint",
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
     "attended": true,
     "is_today": true,
     "future": false
    }
   ],
   "placement_done": true,
   "created_at": "2026-12-05T19:41:43"
  }
 },
 {
  "method": "POST",
  "path": "/api/user/password",
  "body": {
   "current_password": "example-only",
   "new_password": "example-only"
  },
  "status": 200,
  "data": {
   "success": true
  }
 },
 {
  "method": "DELETE",
  "path": "/api/user/avatar",
  "body": null,
  "status": 200,
  "data": {
   "id": 1,
   "username": "demo",
   "nickname": "데모학생",
   "avatar_url": "",
   "exp": 30,
   "level": 1,
   "tier_name": "새싹 탐험가 (Lv.1)",
   "tier_level": 1,
   "curr_level_exp": 0,
   "next_level_exp": 100,
   "streak": 1,
   "streak_freezes": 0,
   "streak_lost": 0,
   "total_attendance": 1,
   "coins": 77,
   "consumables": {
    "hint": 4,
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
   "badges": [
    "comeback"
   ],
   "title": null,
   "attended_today": true,
   "quest_done": false,
   "quest_claimed": false,
   "solved_count": 0,
   "solved_task_ids": [],
   "vocab_mastered": 0,
   "daily_done_today": false,
   "is_admin": true,
   "skill_level": 1,
   "buddy_color": "mint",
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
     "attended": true,
     "is_today": true,
     "future": false
    }
   ],
   "placement_done": true,
   "created_at": "2026-12-05T19:41:43"
  }
 },
 {
  "method": "GET",
  "path": "/api/admin/users",
  "body": null,
  "status": 200,
  "data": [
   {
    "id": 1,
    "username": "demo",
    "nickname": "데모학생",
    "exp": 30,
    "coins": 77,
    "streak": 1,
    "created_at": "2026-12-05T19:41:43",
    "last_active_date": "2026-12-05",
    "is_admin": false,
    "avatar_url": "",
    "no_password": false,
    "solved": 0,
    "game_clears": 1,
    "level": 1
   },
   {
    "id": 2,
    "username": "friend1",
    "nickname": "친구1",
    "exp": 0,
    "coins": 50,
    "streak": 0,
    "created_at": "2026-12-05T19:41:43",
    "last_active_date": "2026-12-05",
    "is_admin": false,
    "avatar_url": "",
    "no_password": false,
    "solved": 0,
    "game_clears": 0,
    "level": 1
   }
  ]
 },
 {
  "method": "POST",
  "path": "/api/admin/users/2/admin",
  "body": {
   "is_admin": true
  },
  "status": 200,
  "data": {
   "success": true
  }
 },
 {
  "method": "POST",
  "path": "/api/admin/users/2/reset-password",
  "body": null,
  "status": 200,
  "data": {
   "temp_password": "example-only"
  }
 },
 {
  "method": "DELETE",
  "path": "/api/admin/users/2",
  "body": null,
  "status": 200,
  "data": {
   "success": true
  }
 },
 {
  "method": "POST",
  "path": "/api/auth/logout",
  "body": null,
  "status": 200,
  "data": {
   "success": true
  }
 }
];
