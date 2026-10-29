from typing import List, Dict, Any, Optional

CURRICULUM: List[Dict[str, Any]] = [
    {
        "id": "cat_basics",
        "title": "1. 출력과 변수 기초",
        "description": "printf로 화면에 글자를 띄우고 int 변수를 만들어보자!",
        "badge": "기초 1단계",
        "problems": ["p1", "p2", "p3"]
    },
    {
        "id": "cat_conditions",
        "title": "2. 조건문 (if / else)",
        "description": "상황에 따라 다른 결정을 내리는 코드를 작성해보자!",
        "badge": "조건 2단계",
        "problems": ["p4", "p5", "p6"]
    },
    {
        "id": "cat_loops",
        "title": "3. 반복문 (for / while)",
        "description": "컴퓨터의 가장 강력한 무기! 반복 작업을 시켜보자!",
        "badge": "반복 3단계",
        "problems": ["p7", "p8", "p9"]
    },
    {
        "id": "cat_collections",
        "title": "4. 배열과 서식 지정자",
        "description": "여러 개의 데이터를 배열에 담고 printf 서식으로 출력해보자!",
        "badge": "배열 4단계",
        "problems": ["p10", "p11", "p12"]
    },
    {
        "id": "cat_functions",
        "title": "5. 함수 만들기",
        "description": "자주 쓰는 코드를 나만의 마법 주문(함수)으로 묶어보자!",
        "badge": "함수 5단계",
        "problems": ["p13", "p14"]
    },
    {
        "id": "cat_pointers",
        "title": "6. 포인터 첫걸음",
        "description": "C언어의 핵심! 메모리 주소(&)와 포인터(*)를 다뤄보자!",
        "badge": "포인터 6단계",
        "problems": ["p15", "p16"]
    }
]

_MAIN_OPEN = "#include <stdio.h>\n\nint main(void) {\n"
_MAIN_CLOSE = "    return 0;\n}\n"


def _main(body: str) -> str:
    """main 함수 틀 안에 본문을 넣은 완전한 C 프로그램을 만든다."""
    return _MAIN_OPEN + body + _MAIN_CLOSE


PROBLEMS: Dict[str, Dict[str, Any]] = {
    "p1": {
        "id": "p1",
        "category_id": "cat_basics",
        "type": "fill_blank",
        "title": "Hello, C! 출력하기",
        "difficulty": 1,
        "exp": 15,
        "description": "화면에 `Hello, C!`라는 인사말을 출력하도록 빈칸(`___`)을 채워주세요.",
        "concept_guide": "💡 **출력 함수 printf()**\n- C언어에서 화면에 문장을 보여줄 때는 `printf()` 함수를 사용해요.\n- 쓰려면 맨 위에 `#include <stdio.h>`가 꼭 있어야 해요.\n- 글자(문자열)는 큰따옴표(\")로 감싸고, `\\n`은 줄바꿈이에요.\n```c\nprintf(\"안녕 세상아!\\n\");\n```",
        "starter_code": _main('    // 빈칸 ___ 부분을 올바른 함수 이름으로 바꿔보세요!\n    ___("Hello, C!\\n");\n'),
        "solution_code": _main('    printf("Hello, C!\\n");\n'),
        "expected_output": "Hello, C!\n",
        "hint_1": "화면에 글자를 출력해주는 대표적인 C언어 표준 함수 이름은 무엇일까요? print 뒤에 '서식(format)'의 f가 붙어요.",
        "hint_2": "정답은 바로 `printf` 입니다. `printf(\"Hello, C!\\n\");` 와 같이 작성해보세요!"
    },
    "p2": {
        "id": "p2",
        "category_id": "cat_basics",
        "type": "bug_hunt",
        "title": "세미콜론 버그를 잡아라!",
        "difficulty": 1,
        "exp": 20,
        "description": "아래 코드는 문장 끝에 꼭 있어야 할 기호가 빠져서 컴파일 에러가 나고 있어요. 코드를 고쳐서 정상 실행되게 만들어보세요.",
        "concept_guide": "💡 **문장의 끝은 세미콜론(;)**\n- C언어는 줄바꿈이 아니라 **세미콜론(;)**으로 문장이 끝났다는 걸 알아요.\n- `printf(...)`, `int a = 1`, `return 0` 같은 문장 끝에는 반드시 `;`를 붙여야 합니다!\n- 단, `#include`나 `{ }` 블록 뒤에는 붙이지 않아요.",
        "starter_code": _main('    // 아래 코드에서 문법 오류를 찾아 바르게 고쳐보세요!\n    printf("안녕, C언어!\\n")\n'),
        "solution_code": _main('    printf("안녕, C언어!\\n");\n'),
        "expected_output": "안녕, C언어!\n",
        "hint_1": "5번째 줄 `printf(...)` 문장의 맨 끝을 보세요. C언어 문장을 끝맺는 기호가 있나요?",
        "hint_2": '`printf("안녕, C언어!\\n");` 처럼 닫는 괄호 뒤에 세미콜론(`;`)을 붙여주세요.'
    },
    "p3": {
        "id": "p3",
        "category_id": "cat_basics",
        "type": "full_code",
        "title": "나이 계산기 만들기",
        "difficulty": 1,
        "exp": 25,
        "description": "올해 연도 `2026`이 담긴 변수 `current_year`와 태어난 연도 `2012`가 담긴 변수 `birth_year`를 이용해 나이(`current_year - birth_year`)를 계산하고 `printf()`로 출력하세요.",
        "concept_guide": "💡 **정수 변수와 %d 출력**\n- `int 변수이름 = 값;` 형태로 정수 변수를 만들어요.\n- 정수를 출력할 때는 printf 안에 서식 지정자 `%d`를 쓰고, 뒤에 값을 넘겨요.\n```c\nint a = 10;\nint b = 3;\nprintf(\"%d\\n\", a - b);  // 7 출력\n```",
        "starter_code": _main('    // 올해 연도(2026)와 태어난 연도(2012)를 뺀 값을 출력하세요.\n    int current_year = 2026;\n    int birth_year = 2012;\n\n    // 여기에 코드를 작성하세요\n\n'),
        "solution_code": _main('    int current_year = 2026;\n    int birth_year = 2012;\n    printf("%d\\n", current_year - birth_year);\n'),
        "expected_output": "14\n",
        "hint_1": "`printf(\"%d\\n\", current_year - birth_year);` 처럼 계산식을 printf에 넘기거나, 새 변수에 결과를 담아 출력해보세요.",
        "hint_2": "`int age = current_year - birth_year;` 다음 줄에 `printf(\"%d\\n\", age);`를 적어주면 완성돼요!"
    },
    "p4": {
        "id": "p4",
        "category_id": "cat_conditions",
        "type": "fill_blank",
        "title": "합격/불합격 판별 if문",
        "difficulty": 1,
        "exp": 20,
        "description": "점수 `score`가 80점 **이상**이면 `\"합격!\"`을 출력하고, 그렇지 않으면 `\"재시험\"`을 출력하는 if-else 문을 완성해보세요. 빈칸 `___`에 알맞은 비교 연산자를 채워주세요.",
        "concept_guide": "💡 **if - else 조건문 문법**\n- `if (조건) { ... }` 조건이 참일 때 실행\n- `else { ... }` 조건이 거짓일 때 실행\n- 조건은 반드시 **소괄호 ( )** 안에, 실행할 문장은 **중괄호 { }** 안에 넣어요.\n- 비교 연산자: `>` 초과, `>=` 이상, `<` 미만, `<=` 이하, `==` 같다, `!=` 다르다",
        "starter_code": _main('    int score = 80;\n\n    if (score ___ 80) {\n        printf("합격!\\n");\n    } else {\n        printf("재시험\\n");\n    }\n'),
        "solution_code": _main('    int score = 80;\n\n    if (score >= 80) {\n        printf("합격!\\n");\n    } else {\n        printf("재시험\\n");\n    }\n'),
        "expected_output": "합격!\n",
        "hint_1": "점수가 딱 80점일 때도 합격이어야 해요. '크다(>)'만으로는 부족하겠죠? '크거나 같다'는 어떻게 쓸까요?",
        "hint_2": "빈칸에 `>=` 를 넣어주세요! (`>`와 `=`를 붙여서 씁니다)"
    },
    "p5": {
        "id": "p5",
        "category_id": "cat_conditions",
        "type": "bug_hunt",
        "title": "대입(=)과 비교(==)의 함정",
        "difficulty": 2,
        "exp": 25,
        "description": "오늘 날씨는 비(`2`)인데 프로그램이 자꾸 `\"소풍 가자!\"`를 출력해요! 컴파일 에러도 없는데 왜 그럴까요? 같음을 비교하는 올바른 연산자로 고쳐주세요.",
        "concept_guide": "💡 **비교 연산자 vs 대입 연산자**\n- `=` : 변수에 값을 넣는 **대입 연산자**\n- `==` : 두 값이 같은지 비교하는 **비교 연산자**\n- C언어에서 `if (weather = 1)`은 에러가 아니라 weather에 1을 **넣어버리고**, 결과 1(참)로 판단해요. 그래서 조건이 항상 참이 되는 무서운 버그가 생겨요!",
        "starter_code": _main('    int weather = 2;  // 1: 맑음, 2: 비\n\n    // 아래 if문 라인에서 버그를 찾아 수정하세요!\n    if (weather = 1) {\n        printf("소풍 가자!\\n");\n    } else {\n        printf("집에서 쉬자!\\n");\n    }\n'),
        "solution_code": _main('    int weather = 2;  // 1: 맑음, 2: 비\n\n    if (weather == 1) {\n        printf("소풍 가자!\\n");\n    } else {\n        printf("집에서 쉬자!\\n");\n    }\n'),
        "expected_output": "집에서 쉬자!\n",
        "hint_1": "7번째 줄 `if (weather = 1)` 에서 `=` 기호 개수를 확인해보세요. 지금은 비교가 아니라 대입을 하고 있어요.",
        "hint_2": "같음을 비교할 때는 `if (weather == 1)` 처럼 `=` 기호를 두 번 써야 합니다."
    },
    "p6": {
        "id": "p6",
        "category_id": "cat_conditions",
        "type": "full_code",
        "title": "짝수/홀수 판별하기",
        "difficulty": 2,
        "exp": 30,
        "description": "변수 `num = 7`이 주어졌을 때, 2로 나눈 나머지(`num % 2`)가 0이면 `\"짝수\"`, 아니면 `\"홀수\"`를 출력하는 if-else 문을 직접 작성하세요.",
        "concept_guide": "💡 **나머지 연산자 (%)**\n- `num % 2 == 0` : 2로 나눈 나머지가 0이면 짝수!\n- 짝수가 아니면 홀수입니다.\n```c\nif (num % 2 == 0) {\n    printf(\"짝수\\n\");\n}\n```",
        "starter_code": _main('    int num = 7;\n    // if - else 문을 직접 작성해보세요!\n\n'),
        "solution_code": _main('    int num = 7;\n    if (num % 2 == 0) {\n        printf("짝수\\n");\n    } else {\n        printf("홀수\\n");\n    }\n'),
        "expected_output": "홀수\n",
        "hint_1": "`if (num % 2 == 0) { ... } else { ... }` 형태로, 각 블록 안에 `printf(\"짝수\\n\");`와 `printf(\"홀수\\n\");`를 적어보세요.",
        "hint_2": "조건은 소괄호 ( ) 안에, 실행할 문장은 중괄호 { } 안에! 문장 끝 세미콜론(;)도 잊지 마세요."
    },
    "p7": {
        "id": "p7",
        "category_id": "cat_loops",
        "type": "fill_blank",
        "title": "1부터 5까지 반복 출력하기",
        "difficulty": 1,
        "exp": 20,
        "description": "for문의 조건식 빈칸을 채워 숫자 1, 2, 3, 4, 5를 순서대로 한 줄씩 출력하도록 만들어보세요.",
        "concept_guide": "💡 **for문의 세 부분**\n- `for (초기식; 조건식; 증감식)` : 조건식이 참인 동안 반복해요.\n- `i < 5`는 5를 **포함하지 않고**, `i <= 5`는 5를 **포함**해요!\n```c\nfor (int i = 1; i <= 3; i++) {  // 1, 2, 3 반복\n    printf(\"%d\\n\", i);\n}\n```",
        "starter_code": _main('    // 1부터 5까지 출력되도록 조건식의 빈칸을 채워보세요!\n    for (int i = 1; i ___ 5; i++) {\n        printf("%d\\n", i);\n    }\n'),
        "solution_code": _main('    for (int i = 1; i <= 5; i++) {\n        printf("%d\\n", i);\n    }\n'),
        "expected_output": "1\n2\n3\n4\n5\n",
        "hint_1": "`i < 5`를 쓰면 4까지만 나와요. 5까지 포함하려면 어떤 비교 연산자가 필요할까요?",
        "hint_2": "빈칸에 '작거나 같다'를 뜻하는 `<=` 를 넣어주세요!"
    },
    "p8": {
        "id": "p8",
        "category_id": "cat_loops",
        "type": "bug_hunt",
        "title": "while문 무한 루프 탈출시키기",
        "difficulty": 2,
        "exp": 30,
        "description": "아래 코드는 `count`가 증가하지 않아 영원히 멈추지 않는 무한 루프에 빠집니다! 반복할 때마다 `count`가 1씩 늘어나도록 수정해주세요.",
        "concept_guide": "💡 **while문과 증감식**\n- `while (조건) { ... }` 은 조건이 참인 동안 계속 실행돼요.\n- 조건에 쓰인 변수의 값을 바꾸지 않으면 영원히 멈추지 않습니다!\n- `count++;` 또는 `count += 1;`을 꼭 넣어주어야 해요.",
        "starter_code": _main('    // 이대로 실행하면 시간 초과가 발생해요!\n    int count = 1;\n    while (count <= 3) {\n        printf("%d\\n", count);\n        // 여기에 count를 1씩 증가시키는 코드를 추가하세요!\n    }\n'),
        "solution_code": _main('    int count = 1;\n    while (count <= 3) {\n        printf("%d\\n", count);\n        count++;\n    }\n'),
        "expected_output": "1\n2\n3\n",
        "hint_1": "while문 중괄호 { } 안쪽에 `count++;`를 추가하여 매 턴마다 count를 키워주세요.",
        "hint_2": "`printf(\"%d\\n\", count);` 바로 다음 줄에 `count++;`를 적으면 완료!"
    },
    "p9": {
        "id": "p9",
        "category_id": "cat_loops",
        "type": "full_code",
        "title": "1부터 10까지의 총합 구하기",
        "difficulty": 2,
        "exp": 35,
        "description": "변수 `total = 0`을 이용하고, `for`문으로 1부터 10까지 더한 최종 결과값(`55`)을 `printf()`로 출력하세요.",
        "concept_guide": "💡 **누적 합산 패턴**\n- 합계를 담을 변수를 0으로 먼저 준비해요 (`int total = 0;`).\n- 반복문을 돌면서 `total += i;`로 하나씩 더해줍니다.\n- 반복이 모두 끝난 뒤(for문 중괄호 밖에서) `printf`로 출력해요!",
        "starter_code": _main('    int total = 0;\n    // for문을 작성하여 1부터 10까지 더한 뒤 total을 출력하세요\n\n'),
        "solution_code": _main('    int total = 0;\n    for (int i = 1; i <= 10; i++) {\n        total += i;\n    }\n    printf("%d\\n", total);\n'),
        "expected_output": "55\n",
        "hint_1": "`for (int i = 1; i <= 10; i++) { total += i; }` 를 작성하고, for문 바깥에서 `printf(\"%d\\n\", total);`을 해주세요.",
        "hint_2": "printf를 for문 중괄호 **안**에 넣으면 매번 출력돼요. 중괄호 **밖**에 두어야 최종 합계만 깔끔하게 출력됩니다!"
    },
    "p10": {
        "id": "p10",
        "category_id": "cat_collections",
        "type": "fill_blank",
        "title": "문자열 서식 지정자 채우기",
        "difficulty": 1,
        "exp": 20,
        "description": "문자 배열 `name`에 담긴 이름을 `이름: 민준` 형태로 출력하려 합니다. printf의 서식 지정자 빈칸을 채워보세요.",
        "concept_guide": "💡 **printf 서식 지정자**\n- `%d` : 정수 (int)\n- `%f` : 실수 (float, double)\n- `%c` : 문자 하나 (char)\n- `%s` : 문자열 (char 배열)\n```c\nchar city[] = \"서울\";\nprintf(\"도시: %s\\n\", city);  // 도시: 서울\n```",
        "starter_code": _main('    char name[] = "민준";\n    // 빈칸에 문자열용 서식 지정자를 완성해보세요!\n    printf("이름: %___\\n", name);\n'),
        "solution_code": _main('    char name[] = "민준";\n    printf("이름: %s\\n", name);\n'),
        "expected_output": "이름: 민준\n",
        "hint_1": "문자열(string)을 출력하는 서식 지정자는 영어 단어 string의 첫 글자를 써요.",
        "hint_2": "빈칸에 `s`를 넣어 `%s`로 만들어주시면 됩니다!"
    },
    "p11": {
        "id": "p11",
        "category_id": "cat_collections",
        "type": "bug_hunt",
        "title": "배열 인덱스는 0부터 시작!",
        "difficulty": 2,
        "exp": 25,
        "description": "배열 `nums`의 첫 번째 값인 `10`을 출력하려 했는데 엉뚱한 값이 나오고 있어요! 올바른 첫 번째 인덱스로 고쳐주세요.",
        "concept_guide": "💡 **0-based Indexing (배열 인덱스)**\n- C언어 배열의 첫 번째 칸은 1번이 아니라 **0번**입니다!\n- 크기가 3인 배열은 0, 1, 2번 칸까지만 있어요. 3번 칸은 배열 **밖**이에요.\n```c\nint nums[3] = {10, 20, 30};\nprintf(\"%d\\n\", nums[0]);  // 10 출력\n```",
        "starter_code": _main('    int nums[3] = {10, 20, 30};\n    // 아래 인덱스를 고쳐서 첫 번째 값 10을 출력해보세요!\n    printf("%d\\n", nums[1]);\n'),
        "solution_code": _main('    int nums[3] = {10, 20, 30};\n    printf("%d\\n", nums[0]);\n'),
        "expected_output": "10\n",
        "hint_1": "`nums[1]`은 두 번째 칸인 20을 가리켜요. 첫 번째 칸을 가리키는 번호는 무엇일까요?",
        "hint_2": "`nums[0]`으로 바꿔보세요!"
    },
    "p12": {
        "id": "p12",
        "category_id": "cat_collections",
        "type": "full_code",
        "title": "배열 점수의 총합 구하기",
        "difficulty": 2,
        "exp": 30,
        "description": "점수 배열 `scores = {80, 95, 70, 100, 85}`의 모든 값을 for문으로 더해서 총합(`430`)을 출력하세요.",
        "concept_guide": "💡 **배열과 for문은 단짝**\n- 인덱스 `i`를 0부터 (배열 크기 - 1)까지 늘리며 `scores[i]`로 하나씩 꺼내요.\n```c\nint arr[3] = {1, 2, 3};\nfor (int i = 0; i < 3; i++) {\n    printf(\"%d\\n\", arr[i]);\n}\n```",
        "starter_code": _main('    int scores[5] = {80, 95, 70, 100, 85};\n    int total = 0;\n    // for문으로 scores의 모든 값을 total에 더한 뒤 출력하세요\n\n'),
        "solution_code": _main('    int scores[5] = {80, 95, 70, 100, 85};\n    int total = 0;\n    for (int i = 0; i < 5; i++) {\n        total += scores[i];\n    }\n    printf("%d\\n", total);\n'),
        "expected_output": "430\n",
        "hint_1": "`for (int i = 0; i < 5; i++)` 안에서 `total += scores[i];`를 하고, 반복이 끝난 뒤 total을 출력하세요.",
        "hint_2": "배열 크기가 5이므로 인덱스는 0~4예요. 조건을 `i <= 5`로 쓰면 배열 밖을 읽게 되니 `i < 5`로!"
    },
    "p13": {
        "id": "p13",
        "category_id": "cat_functions",
        "type": "fill_blank",
        "title": "두 수를 더하는 함수 만들기",
        "difficulty": 1,
        "exp": 25,
        "description": "함수의 반환 자료형과 결괏값을 돌려주는 키워드 빈칸을 채워 `add(3, 5)`가 8을 반환하게 만드세요.",
        "concept_guide": "💡 **함수 정의와 반환 (return)**\n- `반환자료형 함수이름(매개변수) { ... }` 형태로 만들어요.\n- 정수를 돌려주는 함수라면 반환 자료형은 `int`예요.\n- 결과를 호출한 곳으로 돌려줄 때는 `return 값;`을 씁니다.\n```c\nint get_ten(void) {\n    return 10;\n}\n```",
        "starter_code": '#include <stdio.h>\n\n___ add(int a, int b) {\n    ___ a + b;\n}\n\nint main(void) {\n    int result = add(3, 5);\n    printf("%d\\n", result);\n    return 0;\n}\n',
        "solution_code": '#include <stdio.h>\n\nint add(int a, int b) {\n    return a + b;\n}\n\nint main(void) {\n    int result = add(3, 5);\n    printf("%d\\n", result);\n    return 0;\n}\n',
        "expected_output": "8\n",
        "hint_1": "첫 번째 빈칸은 '정수'를 뜻하는 3글자 자료형, 두 번째 빈칸은 결괏값을 돌려줄 때 쓰는 영어 단어입니다.",
        "hint_2": "첫 번째 빈칸은 `int`, 두 번째 빈칸은 `return` 입니다!"
    },
    "p14": {
        "id": "p14",
        "category_id": "cat_functions",
        "type": "full_code",
        "title": "제곱(Square)을 구해주는 함수",
        "difficulty": 2,
        "exp": 30,
        "description": "정수 `x`를 받아 그 수의 제곱(`x * x`)을 반환하는 함수 `int square(int x)`를 main 위에 정의하고, main에서 `square(4)`의 결과를 출력하세요.",
        "concept_guide": "💡 **함수 작성 규칙**\n1. main **위쪽**에 `int square(int x) { ... }` 정의\n2. 중괄호 안에서 `return x * x;`\n3. main 안에서 `printf(\"%d\\n\", square(4));` 호출\n- C는 위에서 아래로 읽기 때문에, 함수를 main보다 먼저 만들어야 해요!",
        "starter_code": '#include <stdio.h>\n\n// 여기에 square 함수를 만드세요\n\n\nint main(void) {\n    // square(4)를 호출하여 출력해보세요\n\n    return 0;\n}\n',
        "solution_code": '#include <stdio.h>\n\nint square(int x) {\n    return x * x;\n}\n\nint main(void) {\n    printf("%d\\n", square(4));\n    return 0;\n}\n',
        "expected_output": "16\n",
        "hint_1": "`int square(int x) { return x * x; }`를 main 위에 적고, main 안에서 `printf(\"%d\\n\", square(4));`를 호출해보세요.",
        "hint_2": "C언어에는 거듭제곱 연산자가 없어요. (`^`는 거듭제곱이 아니라 비트 연산이에요!) `x * x`처럼 직접 곱해주세요!"
    },
    "p15": {
        "id": "p15",
        "category_id": "cat_pointers",
        "type": "fill_blank",
        "title": "주소 연산자 & 로 포인터 만들기",
        "difficulty": 2,
        "exp": 25,
        "description": "포인터 `p`가 변수 `x`의 **메모리 주소**를 가리키도록 빈칸을 채워보세요. 그러면 `*p`로 x의 값 10을 꺼낼 수 있어요.",
        "concept_guide": "💡 **주소 연산자(&)와 역참조(*)**\n- `&x` : 변수 x가 저장된 **메모리 주소**\n- `int *p = &x;` : 포인터 p에 x의 주소를 저장\n- `*p` : p가 가리키는 곳의 **값** (= x의 값)\n```c\nint a = 5;\nint *ptr = &a;\nprintf(\"%d\\n\", *ptr);  // 5 출력\n```",
        "starter_code": _main('    int x = 10;\n    // 빈칸에 \'주소\'를 구하는 연산자를 넣어보세요!\n    int *p = ___x;\n    printf("%d\\n", *p);\n'),
        "solution_code": _main('    int x = 10;\n    int *p = &x;\n    printf("%d\\n", *p);\n'),
        "expected_output": "10\n",
        "hint_1": "scanf에서 변수 앞에 붙이던 기호를 떠올려보세요. 그 기호가 바로 '이 변수의 주소'라는 뜻이에요.",
        "hint_2": "빈칸에 앰퍼샌드 `&`를 넣어 `int *p = &x;`로 완성해주세요!"
    },
    "p16": {
        "id": "p16",
        "category_id": "cat_pointers",
        "type": "full_code",
        "title": "포인터로 두 변수 값 바꾸기 (swap)",
        "difficulty": 3,
        "exp": 40,
        "description": "두 정수의 주소를 받아 값을 서로 바꾸는 함수 `void swap(int *x, int *y)`를 완성하세요. main에서 `a = 3, b = 7`을 바꾼 결과 `7 3`이 출력되어야 합니다.",
        "concept_guide": "💡 **포인터로 함수 밖의 변수 바꾸기 (Call by Address)**\n- C언어 함수는 값을 **복사**해서 받기 때문에, 그냥 `int x`로 받으면 원래 변수는 안 바뀌어요.\n- 주소(`&a`)를 넘기고, 함수 안에서 `*x`로 원래 자리의 값을 바꿔야 해요.\n- 바꿀 때는 임시 변수가 필요해요!\n```c\nint temp = *x;\n*x = *y;\n*y = temp;\n```",
        "starter_code": '#include <stdio.h>\n\nvoid swap(int *x, int *y) {\n    // 여기에 두 값을 바꾸는 코드를 작성하세요\n\n}\n\nint main(void) {\n    int a = 3, b = 7;\n    swap(&a, &b);\n    printf("%d %d\\n", a, b);\n    return 0;\n}\n',
        "solution_code": '#include <stdio.h>\n\nvoid swap(int *x, int *y) {\n    int temp = *x;\n    *x = *y;\n    *y = temp;\n}\n\nint main(void) {\n    int a = 3, b = 7;\n    swap(&a, &b);\n    printf("%d %d\\n", a, b);\n    return 0;\n}\n',
        "expected_output": "7 3\n",
        "hint_1": "`*x = *y;`를 바로 하면 x 자리의 원래 값이 사라져요. 먼저 `int temp = *x;`로 따로 보관해두세요.",
        "hint_2": "`int temp = *x;` → `*x = *y;` → `*y = temp;` 순서로 세 줄을 작성하면 완성!"
    }
}

def get_curriculum_list():
    return CURRICULUM

def get_problem_detail(problem_id: str) -> Optional[Dict[str, Any]]:
    prob = PROBLEMS.get(problem_id)
    if not prob:
        return None
    # 정답 코드와 힌트(소모품 힌트권으로만 열람)는 상세 응답에 포함하지 않음
    return {k: v for k, v in prob.items() if k not in ("solution_code", "hint_1", "hint_2")}

def get_problem_for_grading(problem_id: str) -> Optional[Dict[str, Any]]:
    return PROBLEMS.get(problem_id)
