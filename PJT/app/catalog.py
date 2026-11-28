"""
게이미피케이션 카탈로그 (아바타 아이템 / 학습 소모품 / 호칭 / 일일 퀘스트 / 레벨)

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
    "hat_crown":    {"name": "파이썬 마스터 왕관",  "category": "hat", "emoji": "👑", "price": 300, "rarity": "epic"},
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
# 학습 소모품: 힌트는 공짜가 아니라 출석·퀘스트·호칭으로 번 재화로 산다
# ---------------------------------------------------------------------------
CONSUMABLES: Dict[str, Dict[str, Any]] = {
    "hint":      {"name": "힌트권",       "emoji": "💡", "price": 30,
                  "desc": "코드 과제의 단계별 힌트 1개를 열어요. 한 번 연 힌트는 다시 볼 때 무료예요."},
    "fifty":     {"name": "반반 선택권",  "emoji": "✂️", "price": 25,
                  "desc": "하루 3제·퀴즈에서 틀린 선택지 2개를 지워요"},
    "booster":   {"name": "보상 부스터",  "emoji": "🚀", "price": 40,
                  "desc": "켜두면 다음 코드 과제 첫 통과 보상이 2배!"},
}
BUNDLES: Dict[str, Dict[str, Any]] = {
    "hint_pack3": {"name": "힌트권 3장 묶음", "emoji": "💡", "price": 80, "gives": {"hint": 3},
                   "desc": "힌트권 3장을 10코인 싸게!"},
}
CONSUMABLE_MAX = 99
STARTING_CONSUMABLES: Dict[str, int] = {"hint": 3}

STREAK_FREEZE_PRICE = 50
STREAK_FREEZE_MAX = 2
# 스트릭 복구권: 연속 출석이 끊긴 뒤에 사면, 끊기기 전 기록을 되살려 이어 붙인다
STREAK_RESTORE_PRICE = 120

# ---------------------------------------------------------------------------
# 호칭 (업적) — 획득하면 닉네임 옆에 달 수 있고, 보상으로 힌트권과 코인을 받는다
# ---------------------------------------------------------------------------
BADGES: Dict[str, Dict[str, str]] = {
    "first_task":   {"name": "첫 과제 통과",     "emoji": "🎯", "desc": "코드 과제를 처음으로 통과했어요"},
    "self_solver":  {"name": "자력 해결사",     "emoji": "🧠", "desc": "힌트 없이 코드 과제 5개 통과"},
    "daily_7":      {"name": "출근길 코더",     "emoji": "🚇", "desc": "하루 3제를 7번 완주"},
    "vocab_20":     {"name": "단어장 마스터",   "emoji": "📇", "desc": "개념 단어 20개 외우기"},
    "algo_all":     {"name": "알고리즘 탐험가", "emoji": "🧭", "desc": "알고리즘 모드의 모든 과제 통과"},
    "ds_all":       {"name": "자료구조 건축가", "emoji": "🧱", "desc": "자료구조 모드의 모든 과제 통과"},
    "designer_3":   {"name": "꼼꼼한 설계자",   "emoji": "📐", "desc": "설계 시뮬레이션 3개 합격"},
    "project_1":    {"name": "첫 프로젝트 완성", "emoji": "🚀", "desc": "가상 프로젝트 하나의 과제를 모두 통과"},
    "project_3":    {"name": "프로젝트 메이커", "emoji": "🏆", "desc": "가상 프로젝트 3개 완성"},
    "streak_3":     {"name": "3일 불꽃",        "emoji": "🔥", "desc": "3일 연속 출석"},
    "streak_7":     {"name": "일주일 개근",     "emoji": "📅", "desc": "7일 연속 출석"},
    "quest_clear":  {"name": "퀘스트 완료",     "emoji": "📜", "desc": "일일 퀘스트 보상 상자 첫 개봉"},
    "collector_8":  {"name": "수집가",          "emoji": "🎒", "desc": "아바타 아이템 8개 보유"},
    "comeback":     {"name": "오답 극복",       "emoji": "💪", "desc": "오답 노트 문제를 다시 풀어 해결"},
}
BADGE_REWARD = {"coins": 30, "hint": 1}

# ---------------------------------------------------------------------------
# 일일 퀘스트: 출석·하루 3제는 고정, 나머지 1개는 날짜에 따라 바뀜 (매일 다른 목표 → 지루함 방지)
# ---------------------------------------------------------------------------
QUEST_POOL: Dict[str, Dict[str, Any]] = {
    "attend":  {"title": "출석체크 하기",                    "target": 1},
    "daily":   {"title": "하루 3제 완주하기",                "target": 1},
    "vocab":   {"title": "개념 단어 5개 복습하기",           "target": 5},
    "task":    {"title": "코드 과제 1개 통과하기",           "target": 1},
    "design":  {"title": "설계 시뮬레이션 1번 채점받기",     "target": 1},
    "quiz":    {"title": "레슨 퀴즈 3개 맞히기",             "target": 3},
    "review":  {"title": "오답 노트 문제 1개 다시 맞히기",   "target": 1},
}
QUEST_CHEST_REWARD = {"exp": 20, "coins": 30, "hint": 2}


def quests_for_date(date_str: str) -> List[str]:
    rotating = ["vocab", "task", "design", "quiz", "review"]
    seed = int(hashlib.md5(date_str.encode()).hexdigest(), 16)
    return ["attend", "daily", rotating[seed % len(rotating)]]


# ---------------------------------------------------------------------------
# 레벨(티어): 하나의 표로 통일
# ---------------------------------------------------------------------------
TIERS = [
    (1, "새싹 탐험가", 0),
    (2, "꿈틀 코더", 100),
    (3, "꼼꼼 디버거", 300),
    (4, "알고리즘 탐험가", 600),
    (5, "자료구조 건축가", 1000),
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


# 보상 기준표 (모두 '처음 한 번'만 지급 → 같은 문제 반복으로 보상이 쌓이지 않음)
REWARD_TASK_FIRST = {"coins": 10}                     # + 과제별 exp
REWARD_QUIZ_FIRST = {"exp": 5, "coins": 2}            # 레슨·설계 퀴즈 첫 정답
REWARD_VOCAB_MASTER = {"exp": 3, "coins": 1}          # 단어가 '외운 단어' 상자에 처음 들어갈 때
REWARD_DESIGN_PASS = {"exp": 30, "coins": 15}         # 설계 시뮬레이션 첫 합격
REWARD_PROJECT_DONE = {"exp": 50, "coins": 30, "hint": 1}   # 프로젝트 과제 모두 통과
REWARD_DAILY_DONE = {"exp": 30, "coins": 20, "hint": 1}     # 하루 3제 완주 (하루 한 번)
REWARD_ATTENDANCE = {"exp": 25, "coins": 20, "hint": 1}
