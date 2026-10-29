import re
from typing import List, Dict, Any, Optional

BUG_HUNTER_STAGES: List[Dict[str, Any]] = [
    {
        "id": "bh_1",
        "expected_output": '환영합니다!\n',
        "must_contain": ['printf'],
        "hints": ['printf 문장의 맨 끝을 잘 살펴보세요. C언어 문장을 끝맺는 기호 하나가 빠졌어요.', 'printf("...")___ 처럼 닫는 괄호 뒤에 기호를 붙여요.'],
        "title": "세미콜론 실종 사건!",
        "time_limit": 10,
        "lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    printf(\"환영합니다!\\n\")",
            "    return 0;",
            "}"
        ],
        "bug_line": 3,
        "bug_concept": "문장 끝 세미콜론(;) 누락",
        "explanation": "3번 라인: C언어의 모든 문장은 세미콜론(;)으로 끝나야 해요! `printf(\"환영합니다!\\n\");` 으로 고쳐야 합니다."
    },
    {
        "id": "bh_2",
        "expected_output": '반가워요!\n',
        "must_contain": ['printf'],
        "hints": ['문자열은 큰따옴표로 열고 큰따옴표로 닫아야 해요. 어디가 열리고 어디가 닫혔나요?', 'printf("반가워요!\\n___); 처럼 \\n 뒤에 닫는 따옴표를 넣어보세요.'],
        "title": "따옴표 짝이 맞지 않아!",
        "time_limit": 10,
        "lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    printf(\"반가워요!\\n);",
            "    return 0;",
            "}"
        ],
        "bug_line": 3,
        "bug_concept": "문자열 닫는 따옴표 누락",
        "explanation": "3번 라인: 큰따옴표(\")로 열었으면 문자열 끝에서도 큰따옴표(\")로 닫아주어야 해요! `printf(\"반가워요!\\n\");`"
    },
    {
        "id": "bh_3",
        "expected_output": '준비 완료!\n',
        "must_contain": ['#include <stdio.h>'],
        "hints": ['printf를 쓰기 위해 불러오는 헤더 파일 이름의 철자를 한 글자씩 읽어보세요.', '표준 입출력(standard input/output) → std + io → <std___.h>'],
        "title": "헤더 파일 이름 오타",
        "time_limit": 10,
        "lines": [
            "#include <stdoi.h>",
            "int main(void) {",
            "    printf(\"준비 완료!\\n\");",
            "    return 0;",
            "}"
        ],
        "bug_line": 1,
        "bug_concept": "#include 헤더 파일 이름 오타",
        "explanation": "1번 라인: 표준 입출력 헤더는 `stdoi.h`가 아니라 `stdio.h`(standard input output)예요! `#include <stdio.h>`"
    },
    {
        "id": "bh_4",
        "expected_output": '중학생입니다.\n',
        "must_contain": ['=='],
        "hints": ["조건식에서 '같다'를 비교하는 연산자 모양을 확인해보세요. 지금은 age에 20을 넣어버리고 있어요!", '값을 넣을 때는 =, 같은지 비교할 때는 ___ 를 써요.'],
        "title": "대입 vs 비교",
        "time_limit": 12,
        "lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    int age = 15;",
            "    if (age = 20) printf(\"성인입니다.\\n\");",
            "    else printf(\"중학생입니다.\\n\");",
            "    return 0;",
            "}"
        ],
        "bug_line": 4,
        "bug_concept": "비교 연산자 (==) 대신 대입(=)",
        "explanation": "4번 라인: `age = 20`은 비교가 아니라 age에 20을 넣는 대입이라 조건이 항상 참이 돼요. 같음을 비교할 때는 `==`를 써야 해요!"
    },
    {
        "id": "bh_5",
        "expected_output": '점수: 95\n',
        "must_contain": ['%d'],
        "hints": ['score는 정수(int)예요. 정수를 출력하는 서식 지정자를 쓰고 있나요?', '정수는 %___, 문자열은 %s 로 출력해요.'],
        "title": "서식 지정자 뒤죽박죽",
        "time_limit": 12,
        "lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    int score = 95;",
            "    printf(\"점수: %s\\n\", score);",
            "    return 0;",
            "}"
        ],
        "bug_line": 4,
        "bug_concept": "printf 서식 지정자 불일치",
        "explanation": "4번 라인: `%s`는 문자열용이에요. 정수 score를 출력하려면 `%d`를 써야 해요! 잘못 쓰면 프로그램이 멈출 수도 있어요."
    },
    {
        "id": "bh_6",
        "expected_output": '통과입니다!\n',
        "must_contain": ['if'],
        "hints": ["if문 블록을 여는 괄호와 닫는 괄호의 모양이 서로 같은 종류인지 확인해보세요.", '{ 로 열었으면 ___ 로 닫아요.'],
        "title": "중괄호 짝 맞추기",
        "time_limit": 12,
        "lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    int score = 90;",
            "    if (score >= 60) {",
            "        printf(\"통과입니다!\\n\");",
            "    )",
            "    return 0;",
            "}"
        ],
        "bug_line": 6,
        "bug_concept": "중괄호 { } 짝 불일치",
        "explanation": "6번 라인: 중괄호 `{`로 연 블록을 소괄호 `)`로 닫았어요! 블록은 반드시 `}`로 닫아야 합니다."
    },
    {
        "id": "bh_7",
        "expected_output": '30\n',
        "must_contain": ['nums['],
        "hints": ['크기가 3인 배열의 인덱스는 0부터 시작해요. 마지막 칸의 번호는?', '0, 1, ___ → 마지막 칸은 (크기 - 1)번이에요.'],
        "title": "배열의 마지막 칸은?",
        "time_limit": 12,
        "lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    int nums[3] = {10, 20, 30};",
            "    printf(\"%d\\n\", nums[3]);",
            "    return 0;",
            "}"
        ],
        "bug_line": 4,
        "bug_concept": "배열 인덱스 범위 초과",
        "explanation": "4번 라인: 크기 3인 배열은 nums[0]~nums[2]까지만 있어요. `nums[3]`은 배열 밖의 엉뚱한 메모리를 읽어요! 마지막 값은 `nums[2]`입니다."
    },
    {
        "id": "bh_8",
        "expected_output": '45\n',
        "must_contain": ['for'],
        "hints": ["for문 소괄호 안의 세 부분(초기식, 조건식, 증감식)을 무엇으로 구분하는지 떠올려보세요.", 'for (int i = 1___ i < 10___ i++) 처럼 써요.'],
        "title": "for문의 쉼표 함정",
        "time_limit": 12,
        "lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    int total = 0;",
            "    for (int i = 1, i < 10, i++) {",
            "        total += i;",
            "    }",
            "    printf(\"%d\\n\", total);",
            "    return 0;",
            "}"
        ],
        "bug_line": 4,
        "bug_concept": "for문 구분자 세미콜론(;)",
        "explanation": "4번 라인: for문의 초기식·조건식·증감식은 쉼표(,)가 아니라 세미콜론(;)으로 구분해요! `for (int i = 1; i < 10; i++)`"
    }
]

_PUZZLE_MAIN_STARTER = "#include <stdio.h>\n\nint main(void) {\n    // 퍼즐에서 맞춘 코드를 여기에 직접 입력해보세요\n\n    return 0;\n}\n"

SYNTAX_PUZZLE_STAGES: List[Dict[str, Any]] = [
    {
        "id": "sp_1",
        "must_contain": ['for'],
        "hints": ['for문 머리가 먼저 오고, 반복할 문장은 중괄호 { } 안에 넣어요. 반복이 끝난 뒤 실행할 줄은 } 다음!', 'for (int i = 3; i >= 1; i--) {\n    ___\n}\nprintf("발사!\\n");'],
        "title": "카운트다운 프로그램 조립하기",
        "instruction": "3부터 1까지 카운트다운 후 '발사!'를 외치는 main 함수 안쪽 코드를 순서대로 정렬해보세요.",
        "expected_output": "3\n2\n1\n발사!\n",
        "starter_code": _PUZZLE_MAIN_STARTER,
        "scrambled_lines": [
            {"id": "l2", "text": "    printf(\"%d\\n\", i);", "indent": 1},
            {"id": "l4", "text": "printf(\"발사!\\n\");", "indent": 0},
            {"id": "l1", "text": "for (int i = 3; i >= 1; i--) {", "indent": 0},
            {"id": "l3", "text": "}", "indent": 0}
        ],
        "correct_order": ["l1", "l2", "l3", "l4"]
    },
    {
        "id": "sp_2",
        "must_contain": ['if', 'else'],
        "hints": ["변수를 먼저 선언해야 조건문에서 쓸 수 있어요. if 블록 다음에 '} else {'가 와요.", 'int num = 10;\nif (___) {\n    printf(...);\n} else {\n    printf(...);\n}'],
        "title": "짝수 판별 조건문 퍼즐",
        "instruction": "숫자 10이 짝수인지 판별하는 if-else 문을 올바른 순서로 완성해보세요.",
        "expected_output": "10은 짝수입니다.\n",
        "starter_code": _PUZZLE_MAIN_STARTER,
        "scrambled_lines": [
            {"id": "l3", "text": "    printf(\"%d은 짝수입니다.\\n\", num);", "indent": 1},
            {"id": "l1", "text": "int num = 10;", "indent": 0},
            {"id": "l4", "text": "} else {", "indent": 0},
            {"id": "l6", "text": "}", "indent": 0},
            {"id": "l2", "text": "if (num % 2 == 0) {", "indent": 0},
            {"id": "l5", "text": "    printf(\"%d은 홀수입니다.\\n\", num);", "indent": 1}
        ],
        "correct_order": ["l1", "l2", "l3", "l4", "l5", "l6"]
    },
    {
        "id": "sp_3",
        "must_contain": ['int get_sum', 'return'],
        "hints": ['C는 위에서 아래로 읽어요. 함수는 호출하는 main보다 먼저 정의되어 있어야 해요.', 'int get_sum(int x, int y) {\n    return ___;\n}\nint main(void) {\n    int ans = get_sum(7, 8);\n    ...\n}'],
        "title": "두 수의 합 함수 퍼즐",
        "instruction": "함수를 정의하고 main에서 호출하여 결과를 출력하는 완전한 코드를 조립해보세요. (#include는 이미 있어요)",
        "expected_output": "합계: 15\n",
        "starter_code": "#include <stdio.h>\n\n// 퍼즐에서 맞춘 코드를 아래에 직접 입력해보세요\n\n",
        "scrambled_lines": [
            {"id": "l5", "text": "    int ans = get_sum(7, 8);", "indent": 1},
            {"id": "l2", "text": "    return x + y;", "indent": 1},
            {"id": "l8", "text": "}", "indent": 0},
            {"id": "l4", "text": "int main(void) {", "indent": 0},
            {"id": "l6", "text": "    printf(\"합계: %d\\n\", ans);", "indent": 1},
            {"id": "l1", "text": "int get_sum(int x, int y) {", "indent": 0},
            {"id": "l7", "text": "    return 0;", "indent": 1},
            {"id": "l3", "text": "}", "indent": 0}
        ],
        "correct_order": ["l1", "l2", "l3", "l4", "l5", "l6", "l7", "l8"]
    }
]

# RUR-PLE Style Robot Stages (러플 씨봇 그리드 챌린지). 내부 ID는 기존 진행 기록 호환을 위해 pybot_* 유지
PYBOT_STAGES: List[Dict[str, Any]] = [
    {
        "id": "pybot_1",
        "title": "스테이지 1: 첫 발자국과 에너지 코어",
        "instruction": "로봇 씨봇(CBot)을 앞으로 이동시켜 에너지 코어(비퍼)를 줍고(pick_beeper();) 최종 목표 지점에 도착하세요. 명령 끝에는 세미콜론(;)!",
        "concept": "순차 실행 (Sequence) - 위에서 아래로 명령 실행",
        "grid_size": [5, 5],
        "robot_start": {"x": 0, "y": 2, "dir": "E", "beepers": 0},
        "beepers": [{"x": 2, "y": 2, "count": 1}],
        "walls": [],
        "goal": {"x": 4, "y": 2, "required_beepers": 1},
        "starter_code": "// 여기에 씨봇 코드를 작성하세요\n",
        "hints": [
            "1단계 힌트: move(); 명령어를 2번 실행하여 (2, 2) 위치의 비퍼로 이동한 후 pick_beeper();를 호출하세요.",
            "2단계 힌트: 비퍼를 주운 뒤 다시 move();를 2번 호출하면 깃발(Goal: x=4, y=2)에 도착합니다!"
        ]
    },
    {
        "id": "pybot_2",
        "title": "스테이지 2: 우회전(Turn Right)의 비밀",
        "instruction": "RUR-PLE의 전통적인 규칙! 로봇은 좌회전(turn_left)만 할 수 있습니다. 좌회전을 3번 하거나 함수 void turn_right(void) { ... }를 만들어 모퉁이를 돌파하세요.",
        "concept": "함수 정의 (void 함수) - 반복되는 동작을 하나의 이름으로 묶기",
        "grid_size": [5, 5],
        "robot_start": {"x": 1, "y": 1, "dir": "E", "beepers": 0},
        "beepers": [{"x": 3, "y": 3, "count": 1}],
        "walls": [
            {"x": 1, "y": 2}, {"x": 2, "y": 2}
        ],
        "goal": {"x": 3, "y": 3, "required_beepers": 1},
        "starter_code": "// 여기에 씨봇 코드를 작성하세요\n",
        "hints": [
            "1단계 힌트: 왼쪽으로 3번 돌면 오른쪽(우회전)을 보게 됩니다! void turn_right(void) { } 안에 turn_left();를 3번 적으세요.",
            "2단계 힌트: move(); 2번 전진 -> turn_right(); -> move(); 2번 전진 -> pick_beeper(); 순서로 코드를 짜보세요."
        ]
    },
    {
        "id": "pybot_3",
        "title": "스테이지 3: 반복문(for)으로 코어 수집",
        "instruction": "직선 경로에 놓인 3개의 에너지 코어를 C언어 for 반복문 for (int i = 0; i < 3; i++) { ... } 을 사용해 간결하게 모두 수집해보세요.",
        "concept": "반복문 (for) - 똑같은 코드의 압축",
        "grid_size": [6, 6],
        "robot_start": {"x": 0, "y": 1, "dir": "E", "beepers": 0},
        "beepers": [
            {"x": 1, "y": 1, "count": 1},
            {"x": 2, "y": 1, "count": 1},
            {"x": 3, "y": 1, "count": 1}
        ],
        "walls": [],
        "goal": {"x": 4, "y": 1, "required_beepers": 3},
        "starter_code": "// 여기에 씨봇 코드를 작성하세요\n",
        "hints": [
            "1단계 힌트: for문 중괄호 { } 안에서 move();로 한 칸 전진 후 바로 pick_beeper();로 코어를 줍도록 하세요.",
            "2단계 힌트: 반복이 3번 돌아 3개의 코어를 모두 주운 뒤, for문 중괄호 바깥에서 move();를 1번 더 호출해 깃발에 도착하세요."
        ]
    },
    {
        "id": "pybot_4",
        "title": "스테이지 4: 미로 탈출과 장애물 회피",
        "instruction": "벽(장애물)으로 막힌 길을 피해 지그재그 경로를 계획하고 최종 기지에 비퍼를 놓으세요(put_beeper).",
        "concept": "복합 알고리즘 설계 및 순차 제어",
        "grid_size": [5, 5],
        "robot_start": {"x": 0, "y": 0, "dir": "E", "beepers": 1},
        "beepers": [],
        "walls": [
            {"x": 2, "y": 0}, {"x": 2, "y": 1},
            {"x": 2, "y": 3}, {"x": 2, "y": 4}
        ],
        "goal": {"x": 4, "y": 0, "required_beepers": 0, "required_put": True},
        "starter_code": "// 여기에 씨봇 코드를 작성하세요\n",
        "hints": [
            "1단계 힌트: 벽(x=2) 중에서 y=2 지점이 유일하게 뚫려있는 통로입니다. turn_left();로 방향을 틀어 우회하세요.",
            "2단계 힌트: 목적지 (4, 0)에 도달한 후 put_beeper();를 호출하여 보유한 비퍼를 내려놓아야 클리어됩니다!"
        ]
    }
]

# C Program Flow & Memory Tracer Stages (C 런타임 추적 게임)
FLOW_TRACER_STAGES: List[Dict[str, Any]] = [
    {
        "id": "ft_1",
        "mission": {'instruction': "age 값만 바꿔서 '성인권'이 출력되게 만들어보세요.", 'expected_output': '성인권\n', 'must_contain': ['if (age >= 18)', 'printf("성인권\\n");', 'printf("청소년권\\n");'], 'forbid': [], 'hints': ['if 조건 age >= 18 이 참이 되려면 age는 얼마 이상이어야 할까요?', 'int age = ___; (18 이상의 숫자)로 바꿔보세요.']},
        "title": "조건문 분기와 코드 건너뛰기",
        "concept": "조건문 실행 흐름 (Branching)",
        "explanation": "C 프로그램은 main 함수의 첫 줄부터 위에서 아래로 실행하지만, if 조건식이 거짓(0)이면 if 블록 { } 전체를 건너뛰고 else 블록으로 바로 점프합니다.",
        "code_lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    int age = 16;",
            "    if (age >= 18) {",
            "        printf(\"성인권\\n\");",
            "    } else {",
            "        printf(\"청소년권\\n\");",
            "    }",
            "    return 0;",
            "}"
        ],
        "question": "위 코드가 실행될 때, main 함수 안에서 실제로 실행되는 라인의 올바른 순서는?",
        "options": [
            "3줄 → 4줄 → 5줄 → 6줄 → 7줄 → 9줄 (모두 실행)",
            "3줄 → 4줄 → 7줄 → 9줄 (5줄 건너뜀)",
            "3줄 → 4줄 → 5줄 → 9줄 (7줄 건너뜀)",
            "3줄 → 9줄만 실행"
        ],
        "correct_option": 1,
        "detail_breakdown": "age(16) >= 18 조건이 거짓이므로, 5번째 줄은 전혀 실행하지 않고 건너뛴 뒤 else 블록의 7번째 줄을 실행하고, 9번째 줄 return 0;으로 프로그램을 끝냅니다."
    },
    {
        "id": "ft_2",
        "mission": {'instruction': 'nums 배열의 숫자만 바꿔서 최종 total이 20이 출력되게 해보세요.', 'expected_output': '20\n', 'must_contain': ['int total = 10;', 'for (int i = 0; i < 3; i++)', 'total = total + nums[i];'], 'forbid': ['printf("20', 'total = 20'], 'hints': ['처음 total은 10이에요. 배열 숫자들을 모두 더하면 얼마가 되어야 할까요?', 'nums의 합이 10이 되도록 → int nums[3] = {___, ___, ___};']},
        "title": "반복문과 변수 누적 (Memory Accumulator)",
        "concept": "루프 실행 시 변수 메모리 상태 변화",
        "explanation": "변수는 메모리 속 값을 담는 상자입니다. for문이 한 번 돌 때마다 total 상자에 들어 있던 이전 값에 새 숫자가 더해져 갱신됩니다.",
        "code_lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    int total = 10;",
            "    int nums[3] = {1, 2, 3};",
            "    for (int i = 0; i < 3; i++) {",
            "        total = total + nums[i];",
            "    }",
            "    printf(\"%d\\n\", total);",
            "    return 0;",
            "}"
        ],
        "question": "반복문이 2번째 회전(i가 1일 때)을 마친 직후, 메모리 속 `total`의 값은 얼마일까요?",
        "options": [
            "11",
            "12",
            "13",
            "16"
        ],
        "correct_option": 2,
        "detail_breakdown": "초기 total = 10 → 1회전 후(i=0, nums[0]=1): total = 11 → 2회전 후(i=1, nums[1]=2): total = 11 + 2 = 13이 됩니다!"
    },
    {
        "id": "ft_3",
        "mission": {'instruction': '줄의 순서만 바꿔서 마지막에 150이 출력되게 해보세요.', 'expected_output': '150\n', 'must_contain': ['int score = 50;', 'int bonus = 20;', 'score = score + bonus;', 'bonus = 100;'], 'forbid': ['150'], 'hints': ["지금은 score를 계산하는 줄이 bonus가 100으로 바뀌기 '전에' 실행돼서 70이 돼요.", 'score = score + bonus; 줄을 bonus = ___; 줄 아래로 옮겨보세요.']},
        "title": "변수 덮어쓰기 (대입은 그 순간의 값)",
        "concept": "변수 재대입과 메모리 상자",
        "explanation": "C언어 변수는 메모리 속 자기만의 상자입니다. `score = score + bonus;`는 그 순간 bonus 상자에 든 값을 꺼내 계산할 뿐, 나중에 bonus가 바뀌어도 이미 계산된 score는 다시 바뀌지 않아요.",
        "code_lines": [
            "#include <stdio.h>",
            "int main(void) {",
            "    int score = 50;",
            "    int bonus = 20;",
            "    score = score + bonus;",
            "    bonus = 100;",
            "    printf(\"%d\\n\", score);",
            "    return 0;",
            "}"
        ],
        "question": "위 코드가 끝까지 실행되었을 때, 7번째 줄 printf가 출력하는 값은?",
        "options": [
            "50",
            "70",
            "170",
            "150"
        ],
        "correct_option": 1,
        "detail_breakdown": "5번째 줄에서 score는 50 + 20 = 70이 되었습니다. 그 후 6번째 줄에서 bonus가 100으로 바뀌어도, 이미 계산이 끝난 score 값에는 영향을 주지 않으므로 70이 출력됩니다."
    },
    {
        "id": "ft_4",
        "mission": {'instruction': 'multiply를 호출하는 부분의 숫자만 바꿔서 result가 30이 되게 해보세요.', 'expected_output': '30\n', 'must_contain': ['int multiply(int a, int b)', 'return a * b;', 'int x = 4;', '+ 2'], 'forbid': ['printf("30', 'result = 30'], 'hints': ['result = multiply(x, ?) + 2 가 30이 되려면 multiply의 결과는 얼마여야 할까요?', 'multiply(4, ___) = 28 이 되는 숫자를 찾아보세요.']},
        "title": "함수 호출 스택 (Call Stack & Return)",
        "concept": "함수 호출, 매개변수 전달, 반환(return) 흐름",
        "explanation": "C 프로그램은 항상 main 함수에서 시작합니다. 위에 정의된 함수는 호출되기 전까지 실행되지 않고 기다리다가, 호출되면 실행 흐름이 함수 안으로 점프했다가 return을 만나면 호출한 자리로 돌아옵니다.",
        "code_lines": [
            "#include <stdio.h>",
            "",
            "int multiply(int a, int b) {",
            "    return a * b;",
            "}",
            "",
            "int main(void) {",
            "    int x = 4;",
            "    int result = multiply(x, 3) + 2;",
            "    printf(\"%d\\n\", result);",
            "    return 0;",
            "}"
        ],
        "question": "위 코드에서 4번째 줄 `return a * b;`가 실제로 실행되는 시점은 언제일까요?",
        "options": [
            "프로그램이 시작되는 맨 처음 (3줄 다음)",
            "9번째 줄에서 multiply(x, 3)을 호출하는 순간",
            "8번째 줄 int x = 4;가 실행된 직후",
            "10번째 줄 printf가 끝난 후"
        ],
        "correct_option": 1,
        "detail_breakdown": "함수 정의는 '이런 기능이 있다'고 컴퓨터에 알려둘 뿐입니다. 프로그램은 7번째 줄 main에서 시작하고, 9번째 줄에서 multiply(...)를 실제로 호출하는 순간에야 비로소 4번째 줄로 실행 흐름이 이동합니다."
    }
]

GAME_STAGE_IDS = {
    "pybot": {s["id"] for s in PYBOT_STAGES},
    "tracer": {s["id"] for s in FLOW_TRACER_STAGES},
    "bug": {s["id"] for s in BUG_HUNTER_STAGES},
    "puzzle": {s["id"] for s in SYNTAX_PUZZLE_STAGES},
}


def get_coding_challenge(game: str, stage_id: str) -> Optional[Dict[str, Any]]:
    """직접 코딩 미션의 채점 기준 (expected_output / must_contain / forbid)을 반환."""
    if game == "bug":
        stage = next((s for s in BUG_HUNTER_STAGES if s["id"] == stage_id), None)
        if stage:
            return {"expected_output": stage["expected_output"], "must_contain": stage["must_contain"],
                    "forbid": [], "hints": stage["hints"]}
    elif game == "puzzle":
        stage = next((s for s in SYNTAX_PUZZLE_STAGES if s["id"] == stage_id), None)
        if stage:
            return {"expected_output": stage["expected_output"], "must_contain": stage["must_contain"],
                    "forbid": [], "hints": stage["hints"]}
    elif game == "tracer":
        stage = next((s for s in FLOW_TRACER_STAGES if s["id"] == stage_id), None)
        if stage:
            return dict(stage["mission"])
    return None


def get_game_hints(game: str, stage_id: str) -> List[str]:
    """힌트 문구는 공개 API에 포함하지 않고, 힌트권을 쓴 경우에만 이 함수로 꺼낸다."""
    if game == "pybot":
        stage = next((s for s in PYBOT_STAGES if s["id"] == stage_id), None)
        return [re.sub(r"^\d단계 힌트:\s*", "", h) for h in stage["hints"]] if stage else []
    challenge = get_coding_challenge(game, stage_id)
    return list(challenge["hints"]) if challenge else []


def _public(stages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """힌트를 뺀 스테이지 목록 (힌트는 소모품이므로 미리 내려주지 않음)."""
    result = []
    for s in stages:
        s = {k: v for k, v in s.items() if k != "hints"}
        if "mission" in s:
            s["mission"] = {k: v for k, v in s["mission"].items() if k != "hints"}
        result.append(s)
    return result


def get_bug_hunter_stages():
    return _public(BUG_HUNTER_STAGES)

def get_syntax_puzzle_stages():
    return _public(SYNTAX_PUZZLE_STAGES)

def get_pybot_stages():
    return _public(PYBOT_STAGES)

def get_flow_tracer_stages():
    return _public(FLOW_TRACER_STAGES)
