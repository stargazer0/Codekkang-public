"""
게이미피케이션 카탈로그 (아바타 아이템 / 미니게임 소모품 / 호칭 / 일일 퀘스트 / 레벨)

벤치마킹 포인트
- 듀오링고: 연속 학습(스트릭), 스트릭 보호권, 매일 바뀌는 퀘스트, 주간 리그, 상점의 소모품(아이템)
- Habitica: 학습 보상으로 아바타 장비를 모으고 꾸미기
- 퀴즈 게임의 '찬스' 아이템(50:50, 시간 연장): 힌트는 공짜가 아니라 공부로 번 재화로 산다
"""
import hashlib
from typing import Dict, Any, List

# ---------------------------------------------------------------------------
# 아바타 꾸미기 아이템 (category: hat / glasses / pet / background)
# rarity: common < rare < epic  (상자 드롭 확률과 가격에 반영)
# ---------------------------------------------------------------------------
ITEMS: Dict[str, Dict[str, Any]] = {
    # 모자
    "hat_cap":      {"name": "코더 캡",        "category": "hat", "emoji": "🧢", "price": 0,   "rarity": "common"},
    "hat_ribbon":   {"name": "리본 머리띠",    "category": "hat", "emoji": "🎀", "price": 60,  "rarity": "common"},
    "hat_grad":     {"name": "학사모",         "category": "hat", "emoji": "🎓", "price": 120, "rarity": "rare"},
    "hat_tophat":   {"name": "마법사 모자",    "category": "hat", "emoji": "🎩", "price": 150, "rarity": "rare"},
    "hat_crown":    {"name": "C 마스터 왕관",    "category": "hat", "emoji": "👑", "price": 300, "rarity": "epic"},
    # 안경
    "glasses_round": {"name": "동그란 안경",   "category": "glasses", "emoji": "👓", "price": 60,  "rarity": "common"},
    "glasses_sun":   {"name": "선글라스",      "category": "glasses", "emoji": "🕶️", "price": 120, "rarity": "rare"},
    "glasses_lab":   {"name": "실험실 고글",   "category": "glasses", "emoji": "🥽", "price": 160, "rarity": "rare"},
    # 펫
    "pet_robot":    {"name": "씨봇",            "category": "pet", "emoji": "🤖", "price": 0,   "rarity": "common"},
    "pet_cat":      {"name": "코딩 고양이",     "category": "pet", "emoji": "🐱", "price": 100, "rarity": "common"},
    "pet_duck":     {"name": "러버덕 (디버깅 친구)", "category": "pet", "emoji": "🦆", "price": 150, "rarity": "rare"},
    "pet_owl":      {"name": "밤샘 부엉이",     "category": "pet", "emoji": "🦉", "price": 180, "rarity": "rare"},
    "pet_snake":    {"name": "버그 잡는 뱀",    "category": "pet", "emoji": "🐍", "price": 260, "rarity": "epic"},
    # 배경
    "bg_night":     {"name": "밤하늘",          "category": "background", "emoji": "🌌", "price": 0,   "rarity": "common"},
    "bg_forest":    {"name": "초록 숲",         "category": "background", "emoji": "🌲", "price": 80,  "rarity": "common"},
    "bg_ocean":     {"name": "푸른 바다",       "category": "background", "emoji": "🌊", "price": 100, "rarity": "common"},
    "bg_sunset":    {"name": "노을",            "category": "background", "emoji": "🌇", "price": 140, "rarity": "rare"},
    "bg_galaxy":    {"name": "은하수",          "category": "background", "emoji": "✨", "price": 250, "rarity": "epic"},
}

DEFAULT_INVENTORY: List[str] = ["hat_cap", "pet_robot", "bg_night"]
DEFAULT_EQUIPPED: Dict[str, str] = {"hat": "hat_cap", "pet": "pet_robot", "background": "bg_night"}

# 예전 버전 아이템 ID → 새 아이템 ID (기존 사용자 인벤토리 이전용)
LEGACY_ITEM_MAP: Dict[str, str] = {
    "item-cap": "hat_cap", "item-pet-bot": "pet_robot", "item-crown": "hat_crown",
    "item-wizard": "hat_tophat", "item-glasses": "glasses_round",
    "item-pet-snake": "pet_snake", "item-pet-duck": "pet_duck",
}

RARITY_WEIGHT = {"common": 60, "rare": 30, "epic": 10}

# ---------------------------------------------------------------------------
# 미니게임/학습 소모품: 힌트는 공짜가 아니라 출석·퀘스트·호칭으로 번 재화로 산다
# ---------------------------------------------------------------------------
CONSUMABLES: Dict[str, Dict[str, Any]] = {
    "hint":      {"name": "힌트권",       "emoji": "💡", "price": 30,
                  "desc": "문법 코스·미니게임의 단계별 힌트 1개를 열어요. 한 번 연 힌트는 다시 볼 때 무료예요."},
    "time_plus": {"name": "시간 연장권",  "emoji": "⏱️", "price": 20,
                  "desc": "스피드 버그 헌터에서 버그 찾기 제한 시간 +10초"},
    "fifty":     {"name": "반반 선택권",  "emoji": "✂️", "price": 25,
                  "desc": "런타임 트레이서에서 틀린 선택지 2개를 지워요"},
    "booster":   {"name": "보상 부스터",  "emoji": "🚀", "price": 40,
                  "desc": "켜두면 다음 미니게임 미션 첫 클리어 보상이 2배!"},
}
BUNDLES: Dict[str, Dict[str, Any]] = {
    "hint_pack3": {"name": "힌트권 3장 묶음", "emoji": "💡", "price": 80, "gives": {"hint": 3},
                   "desc": "힌트권 3장을 10코인 싸게!"},
}
CONSUMABLE_MAX = 99
STARTING_CONSUMABLES: Dict[str, int] = {"hint": 3}

STREAK_FREEZE_PRICE = 50
STREAK_FREEZE_MAX = 2

# ---------------------------------------------------------------------------
# 호칭 (업적) — 획득하면 닉네임 옆에 달 수 있고, 보상으로 힌트권과 코인을 받는다
# ---------------------------------------------------------------------------
BADGES: Dict[str, Dict[str, str]] = {
    "first_solve":  {"name": "첫 정답",         "emoji": "🎯", "desc": "문법 문제를 처음으로 맞혔어요"},
    "solve_5":      {"name": "문법 탐험가",     "emoji": "🧭", "desc": "서로 다른 문제 5개 해결"},
    "solve_all":    {"name": "코스 정복자",     "emoji": "🏆", "desc": "문법 코스의 모든 문제 해결"},
    "self_solver":  {"name": "자력 해결사",     "emoji": "🧠", "desc": "힌트 없이 문제 5개 해결"},
    "streak_3":     {"name": "3일 불꽃",        "emoji": "🔥", "desc": "3일 연속 출석"},
    "streak_7":     {"name": "일주일 개근",     "emoji": "📅", "desc": "7일 연속 출석"},
    "gamer_5":      {"name": "미니게임 고수",   "emoji": "🎮", "desc": "미니게임 미션 5개 클리어"},
    "pybot_master": {"name": "로봇 조종사",     "emoji": "🤖", "desc": "씨봇 월드 모든 스테이지 클리어"},
    "bug_master":   {"name": "버그 사냥꾼",     "emoji": "🐞", "desc": "버그 헌터 모든 스테이지 클리어"},
    "quest_clear":  {"name": "퀘스트 완료",     "emoji": "📜", "desc": "일일 퀘스트 보상 상자 첫 개봉"},
    "collector_8":  {"name": "수집가",          "emoji": "🎒", "desc": "아바타 아이템 8개 보유"},
    "comeback":     {"name": "오답 극복",       "emoji": "💪", "desc": "오답 노트 문제를 다시 풀어 해결"},
}
BADGE_REWARD = {"coins": 30, "hint": 1}

# ---------------------------------------------------------------------------
# 일일 퀘스트: 출석·문법 문제는 고정, 나머지 1개는 날짜에 따라 바뀜 (매일 다른 목표 → 지루함 방지)
# ---------------------------------------------------------------------------
QUEST_POOL: Dict[str, Dict[str, Any]] = {
    "attend":  {"title": "출석체크 하기",                      "target": 1},
    "solve":   {"title": "문법 문제 2개 맞히기",               "target": 2},
    "game":    {"title": "미니게임 미션 1개 클리어",           "target": 1},
    "nohint":  {"title": "힌트 없이 문법 문제 1개 맞히기",     "target": 1},
    "review":  {"title": "오답 노트 문제 1개 다시 맞히기",     "target": 1},
    "clean":   {"title": "클린 코드 연구소에서 코드 분석받기", "target": 1},
}
QUEST_CHEST_REWARD = {"exp": 20, "coins": 30, "hint": 2}


def quests_for_date(date_str: str) -> List[str]:
    rotating = ["game", "nohint", "review", "clean"]
    seed = int(hashlib.md5(date_str.encode()).hexdigest(), 16)
    return ["attend", "solve", rotating[seed % len(rotating)]]


# ---------------------------------------------------------------------------
# 레벨(티어): 하나의 표로 통일
# ---------------------------------------------------------------------------
TIERS = [
    (1, "새싹 탐험가", 0),
    (2, "꿈틀 코더", 100),
    (3, "꼼꼼 컴파일러", 300),
    (4, "포인터 탐험가", 600),
    (5, "C언어 마스터", 1000),
    (6, "그랜드 아키텍트", 1500),
]


def tier_for_exp(exp: int) -> Dict[str, Any]:
    idx = 0
    for i, t in enumerate(TIERS):
        if exp >= t[2]:
            idx = i
    level, name, start = TIERS[idx]
    next_exp = TIERS[idx + 1][2] if idx + 1 < len(TIERS) else None
    return {"level": level, "name": name, "curr_level_exp": start, "next_level_exp": next_exp}


# 보상 기준표
REWARD_PROBLEM_FIRST = {"coins": 10}                  # + 문제별 exp
REWARD_GAME_FIRST = {"exp": 15, "coins": 8}
REWARD_ATTENDANCE = {"exp": 25, "coins": 20, "hint": 1}
