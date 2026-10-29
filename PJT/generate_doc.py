import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import os

def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill_hex)
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def create_plan_document(filepath):
    doc = Document()

    # Margin settings
    section = doc.sections[0]
    section.top_margin = Inches(0.9)
    section.bottom_margin = Inches(0.9)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)

    # Color Palette
    PRIMARY = RGBColor(37, 99, 235)     # #2563EB Royal Blue
    SECONDARY = RGBColor(79, 70, 229)   # #4F46E5 Indigo
    DARK_TEXT = RGBColor(30, 41, 59)    # #1E293B Slate Dark
    MUTED = RGBColor(100, 116, 139)     # #64748B Slate Muted
    SUCCESS = RGBColor(16, 185, 129)    # #10B981 Emerald

    # Document Header
    title_p = doc.add_paragraph()
    title_p.paragraph_format.space_before = Pt(14)
    title_p.paragraph_format.space_after = Pt(4)
    run_title = title_p.add_run("CcleCcle 서비스 기획 및 요구사항 명세서")
    run_title.font.name = "맑은 고딕"
    run_title.font.size = Pt(21)
    run_title.font.bold = True
    run_title.font.color.rgb = PRIMARY

    sub_p = doc.add_paragraph()
    sub_p.paragraph_format.space_after = Pt(16)
    run_sub = sub_p.add_run("초·중·고생 및 독학 입문자를 위한 C언어 문법 특화 AI 학습 플랫폼")
    run_sub.font.name = "맑은 고딕"
    run_sub.font.size = Pt(11.5)
    run_sub.font.color.rgb = MUTED

    # Meta Spec Table
    meta_table = doc.add_table(rows=6, cols=2)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_data = [
        ("문서 분류", "프로젝트 종합 서비스 기획서, 요구사항 분석서 및 시스템 명세서"),
        ("타깃 사용자", "초·중·고등학생, 코딩을 혼자 공부해보고 싶은 독학 학생 및 시니어 입문자"),
        ("핵심 기술 스택", "FastAPI (Python 3.13) + gcc(MinGW-w64) C 컴파일 샌드박스, 로컬 LLM 파인튜닝, 순수 웹 표준(Vanilla JS, HTML5, CSS3)"),
        ("팀원 역할 분담", "프론트: 기여자 1, 기여자 3 | 백엔드: 기여자 4, 기여자 2 | AI: 기여자 2, 기여자 4 | DB: 기여자 3 | 기획: 전원"),
        ("주요 마일스톤", "~10/17: 2차 회의 & 1차 구상 | ~10/31: 대략적 아키텍처 및 문제 출제 | 11/24: P-실무 프로젝트 개강"),
        ("핵심 기능 축", "C언어 문법 최우선 문제, gcc 에러 한글 해설, 2단계 스캐폴딩 힌트, 오답노트+비법메모, AI 클린코드, 4대 체득형 미니게임")
    ]
    for idx, (label, val) in enumerate(meta_data):
        row = meta_table.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Inches(1.8)
        c1.width = Inches(4.9)
        set_cell_background(c0, "F1F5F9")
        set_cell_background(c1, "F8FAFC")
        set_cell_margins(c0, 60, 60, 100, 100)
        set_cell_margins(c1, 60, 60, 100, 100)

        p0 = c0.paragraphs[0]
        r0 = p0.add_run(label)
        r0.font.name = "맑은 고딕"
        r0.font.size = Pt(9.5)
        r0.font.bold = True
        r0.font.color.rgb = DARK_TEXT

        p1 = c1.paragraphs[0]
        r1 = p1.add_run(val)
        r1.font.name = "맑은 고딕"
        r1.font.size = Pt(9.5)
        r1.font.color.rgb = DARK_TEXT

    doc.add_paragraph().paragraph_format.space_after = Pt(14)

    def add_h1(text):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(18)
        h.paragraph_format.space_after = Pt(6)
        run = h.add_run(text)
        run.font.name = "맑은 고딕"
        run.font.size = Pt(14)
        run.font.bold = True
        run.font.color.rgb = PRIMARY
        return h

    def add_h2(text):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(4)
        run = h.add_run(text)
        run.font.name = "맑은 고딕"
        run.font.size = Pt(11.5)
        run.font.bold = True
        run.font.color.rgb = SECONDARY
        return h

    def add_body(text, bold_prefix=None):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3.5)
        p.paragraph_format.line_spacing = 1.25
        if bold_prefix:
            r_pre = p.add_run(bold_prefix + " ")
            r_pre.font.name = "맑은 고딕"
            r_pre.font.size = Pt(9.5)
            r_pre.font.bold = True
            r_pre.font.color.rgb = DARK_TEXT
        r = p.add_run(text)
        r.font.name = "맑은 고딕"
        r.font.size = Pt(9.5)
        r.font.color.rgb = DARK_TEXT
        return p

    def add_bullet(text, bold_prefix=None):
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(2.5)
        p.paragraph_format.line_spacing = 1.2
        if bold_prefix:
            r_pre = p.add_run(bold_prefix + " ")
            r_pre.font.name = "맑은 고딕"
            r_pre.font.size = Pt(9.5)
            r_pre.font.bold = True
            r_pre.font.color.rgb = DARK_TEXT
        r = p.add_run(text)
        r.font.name = "맑은 고딕"
        r.font.size = Pt(9.5)
        r.font.color.rgb = DARK_TEXT
        return p

    # 1. 프로젝트 개요 및 기획 배경
    add_h1("1. 프로젝트 개요 및 기획 배경")
    add_h2("1.1 기획 배경 및 문제 정의")
    add_bullet("기존 코딩 테스트 플랫폼(백준, 프로그래머스 등)의 한계: 복잡한 알고리즘과 수학적 사고력 측정에 치중되어 있어, 프로그래밍을 처음 시작하는 입문자에게 진입 장벽이 극도로 높습니다.", "문제 1:")
    add_bullet("C언어 초심자의 좌절 포인트: 세미콜론(;) 누락, 중괄호 짝 불일치, #include 누락, printf 서식 지정자 혼동 등으로 컴파일조차 되지 않을 때, gcc의 영문 에러 메시지를 해석하지 못해 학습 초기(1~2주)에 포기하는 비율이 매우 높습니다. if (x = 1)처럼 컴파일은 되지만 엉뚱하게 동작하는 버그와 메모리 오류도 큰 장벽입니다.", "문제 2:")
    add_bullet("무분별한 AI 정답 노출 방지: 일반적인 생성형 AI는 완성된 정답 코드를 한 번에 제공하여 학습자의 자기주도적 문제 해결 능력을 저해합니다. CcleCcle은 '1단계 오류 라인 및 문법 개념 힌트 -> 2단계 문법 스켈레톤 템플릿'의 단계적 스캐폴딩(Scaffolding)을 제공합니다.", "문제 3:")

    # 2. 팀 구성 및 역할 분담 (R&R)
    add_h1("2. 팀 구성 및 역할 분담 (R&R)")
    add_body("2026-10-17 2차 회의에서 확정된 팀원별 담당 영역 및 책임입니다.")
    role_table = doc.add_table(rows=6, cols=3)
    role_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    role_headers = ["구분", "담당자", "담당 역할 및 주요 산출물"]
    for i, h in enumerate(role_headers):
        cell = role_table.rows[0].cells[i]
        set_cell_background(cell, "2563EB")
        set_cell_margins(cell, 60, 60, 80, 80)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = "맑은 고딕"
        r.font.size = Pt(9.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)

    roles_data = [
        ("프론트엔드", "기여자 1, 기여자 3", "순수 웹 표준(Vanilla JS, HTML5, CSS3) SPA 구현, 에디터 및 콘솔, AI 코치 씨(C) 애니메이션, RUR-PLE 씨봇 그리드 및 미니 C 해석기"),
        ("백엔드", "기여자 4, 기여자 2", "FastAPI API 서버, gcc 컴파일·실행 샌드박스 및 에러 한글 해설, 채점 및 단계별 힌트 라우팅, 오답노트/경험치 로직"),
        ("AI 로직", "기여자 2, 기여자 4", "초중고생 C언어 코칭용 로컬 LLM 파인튜닝 데이터셋 구축, 온디바이스 경량 서빙 연동, 클린코드 정적 분석"),
        ("DB 설계", "기여자 3", "SQLite3 스키마 설계(users, wrong_notes, submissions), 오답노트 아카이빙 및 비법메모 쿼리 최적화"),
        ("기획 및 일정", "팀원 전체", "서비스 종합 기획서 작성, C언어 문법 커리큘럼 및 문제 출제, 마일스톤 WBS 추적 관리")
    ]
    for row_idx, data in enumerate(roles_data, 1):
        for col_idx, text in enumerate(data):
            cell = role_table.rows[row_idx].cells[col_idx]
            set_cell_background(cell, "F8FAFC" if row_idx % 2 == 1 else "FFFFFF")
            set_cell_margins(cell, 50, 50, 80, 80)
            p = cell.paragraphs[0]
            r = p.add_run(text)
            r.font.name = "맑은 고딕"
            r.font.size = Pt(9.0)
            r.font.color.rgb = DARK_TEXT

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    # 3. 프로젝트 마일스톤 및 일정
    add_h1("3. 마일스톤 및 프로젝트 추진 일정")
    add_bullet("10월 17일: 2차 회의 진행 (기술 스택 확정, 5대 핵심 기능 1차 구상, R&R 분담)", "M1 (완료):")
    add_bullet("10월 29일: 서비스 종합 기획서, 요구사항 분석서 및 REST 프로토콜 명세 문서화, 학습 언어 C언어 전환 및 프로토타입 구현", "M2 (완료):")
    add_bullet("~ 10월 31일: 대략적 시스템 아키텍처 구조화 완료, C언어 기초 문법 단계별 문제 출제(빈칸, 버그잡기, 풀코드)", "M3 (진행 중):")
    add_bullet("11월 01일 ~ 11월 15일: 로컬 LLM 파인튜닝 데이터셋 구축 및 온디바이스 연동, 4대 미니게임 고도화", "M4 (예정):")
    add_bullet("11월 16일 ~ 11월 23일: C 실행 샌드박스(컨테이너 격리) 보안 검증, 전체 통합 테스트 및 UI/UX 폴리싱", "M5 (예정):")
    add_bullet("11월 24일: P-실무 프로젝트 개강 및 플랫폼 최종 쇼케이스 시연", "M6 (D-Day):")

    # 4. 사용자 페르소나
    add_h1("4. 사용자 페르소나 및 요구사항 분석")
    add_h2("4.1 타깃 페르소나")
    add_bullet("초·중·고등학생 (청소년): 학교 정보 수업이나 방과후 코딩 입문자. 단순 문법 에러(세미콜론, 중괄호, 따옴표)로 자주 좌절하며, 게이미피케이션(경험치, 레벨, 뱃지, 미니게임)과 친근한 캐릭터 피드백이 학습 지속에 결정적임.", "페르소나 A:")
    add_bullet("독학 학생 및 시니어 입문자: 인터넷 강의나 서적으로 혼자 공부하는 독학자. 물어볼 멘토가 없는 환경에서 오류의 원인을 알지 못해 막막함을 느끼므로, 친절한 스캐폴딩 힌트, 자가 학습용 오답노트 및 비법메모, 또렷한 가독성(고대비 다크테마)이 필수적임.", "페르소나 B:")

    # 5. 1차 구상 기능 목록(10/17) 및 구현 상세
    add_h1("5. 1차 구상 기능 목록 (10/17) 기반 기능 명세서")

    add_h2("5.1 [기능 1] C언어 문법 최우선 문제 출제 및 단계별 힌트 시스템")
    add_bullet("알고리즘 복잡도가 아닌 C언어 기본 문법 개념을 1순위로 배치 (1.printf/변수 -> 2.조건문 -> 3.반복문 -> 4.배열/서식 지정자 -> 5.함수 -> 6.포인터)")
    add_bullet("힌트 수신 동의 여부 선택: 상단 토글 체크박스를 통해 자율적으로 힌트 활성화 여부 결정")
    add_bullet("개념 풀(Full) 설명 드로어: 문제마다 '핵심 문법 개념 쏙쏙 가이드'를 접이식으로 제공하여 필요 시 전체 문법 학습")
    add_bullet("다양한 문제 유형: 빈칸 채우기(fill_blank), 풀코드 작성(full_code), 버그 찾기(bug_hunt). 모든 문제는 #include와 main이 포함된 완전한 C 프로그램으로 실제 gcc 컴파일러가 채점")
    add_bullet("단계별 오답 피드백 규칙: 1차 오답 시 에러 발생 라인 번호와 문법 개념 + 1단계 방향 힌트 제공 -> 2차 이상 오답 시 구체적 문법 구조 스켈레톤 템플릿(2단계) 제공")

    add_h2("5.2 [기능 2] 스마트 오답 노트 (Smart Wrong Note)")
    add_bullet("아카이빙 원칙: 신규 문제를 임의 생성하는 방식이 아니라, 학습자가 실제로 틀렸던 문제와 당시 작성한 실패 코드, 에러 라인, 에러 개념을 데이터베이스에 영구 보관")
    add_bullet("비법 메모 기능: 오답 카드마다 학습자가 스스로 헷갈렸던 이유나 암기 팁을 적고 언제든 수정/저장할 수 있는 메모 에디터 탑재")
    add_bullet("완전 정복(Resolve): 이후 해당 문제를 다시 풀어 성공하면 시스템이 자동으로 상태를 동기화하여 성취감 부여")

    add_h2("5.3 [기능 3] 내 코드 기반 클린 코드 변환 추천 (AI Refactoring Lab)")
    add_bullet("1단계 개선 방향 제시: 학습자가 동작하는 코드를 넣으면, '몇 번 라인을 [어떤 개념(복합 대입 연산자, fgets, #define 상수 등)]을 사용해서 개선해보세요'라고 AI 코치가 방향을 먼저 안내")
    add_bullet("2단계 모범 답안 공개: 학습자가 생각할 기회를 가진 후, 구체적인 문법 템플릿 및 Before/After 비교 코드를 시각화하여 안전하고 깔끔한 C 코드 습관 형성 (gets→fgets, 반복문 strlen 최적화, x = x + 1 → x++, 매직 넘버 → #define)")

    add_h2("5.4 [기능 4] 게이미피케이션 & 레벨 기능")
    add_bullet("경험치 및 6단계 티어 시스템: 문제를 풀 때마다 경험치(EXP) 획득 및 레벨업 (새싹 탐험가 -> 꿈틀 코더 -> 꼼꼼 컴파일러 -> 포인터 탐험가 -> C언어 마스터 -> 그랜드 아키텍트)")
    add_bullet("연속 출석 스트릭(Streak): 매일 연속 학습 일수를 기록하여 데일리 학습 습관 형성 유도")

    add_h2("5.5 [기능 5] 4대 C언어 개념 체득형 미니게임 (10/17 구상 완성)")
    add_bullet("[신규 1] 러플(RUR-PLE) 씨봇 월드: 2D 격자 맵에서 로봇을 move();, turn_left();, pick_beeper();, put_beeper();, for (int i = 0; i < n; i++) 반복문, void 함수로 제어하는 공간 기반 순차·반복·함수 학습 환경 (브라우저 내 미니 C 해석기)")
    add_bullet("[신규 2] C 런타임 트레이서: main에서 시작하는 실행 순서, 조건문 분기 시 블록 건너뛰기, for 루프 시 변수(메모리 상자) 누적, 함수 호출과 return 흐름을 라인 바이 라인으로 추적하는 인터랙티브 퀴즈 + 직접 코딩 미션")
    add_bullet("[기존 1] 스피드 버그 헌터: 제한시간 내 세미콜론·따옴표·헤더 오타·중괄호·=/==·서식 지정자·배열 범위·for 구분자 버그가 있는 라인을 잡아내고 직접 고치는 스피드 게임")
    add_bullet("[기존 2] 신택스 블록 퍼즐: 뒤섞인 C 코드 조각을 중괄호 블록 구조와 함수 정의 순서에 맞게 재배열한 뒤 직접 타이핑해 컴파일하는 논리 퍼즐")

    add_h2("5.6 [기능 6] AI 코치 캐릭터 '씨 (C)' 및 UI/UX 시스템")
    add_bullet("AI 코치 '씨(C)' 마스코트: 4대 감정 상태(대기 Idle, 생각 Thinking, 정답 환호 Success, 오답 격려 Encourage)에 맞춘 다정한 피드백 제공")
    add_bullet("UI/UX 혁신: 불필요한 산만한 이모지를 전면 배제하고, 모던 SVG 아이콘, Fira Code 및 Pretendard 폰트가 조화된 고대비 다크 테마 적용")

    # 6. 시스템 아키텍처 및 기술 명세
    add_h1("6. 시스템 아키텍처 및 기술 명세")
    add_bullet("프론트엔드 (Pure Vanilla Web Stack): 무거운 외부 프레임워크 없이 HTML5, Vanilla CSS3, Vanilla JS (ES6+)로 구현하여 초중고 컴퓨터실 저사양 PC에서도 가볍고 빠르게 동작", "프론트엔드:")
    add_bullet("백엔드 (Python FastAPI + gcc): RESTful API 서버, 요청마다 임시 폴더에서 C 코드를 gcc로 컴파일·실행하는 샌드박스(시간 2.5초·출력 64KB·동시 4개 제한), gcc 에러와 런타임 충돌(메모리 오류, 0 나누기)을 한국어 문법 개념으로 해설. 외부 공개 시 Docker 컨테이너 격리 적용 예정", "백엔드:")
    add_bullet("AI 로직 (Fine-tuned Local LLM): 7B 이하 경량 오픈소스 모델(Qwen2.5-Coder 등)을 4비트 양자화하여 로컬 서빙. C언어 컴파일 에러·런타임 버그 페어 데이터셋으로 초중고생 눈높이 힌트 코칭에 특화된 파인튜닝 구조", "인공지능:")
    add_bullet("데이터베이스 (SQLite3): users(프로필/경험치/스트릭), wrong_notes(오답노트/비법메모), submissions(제출이력)의 3대 핵심 테이블 설계", "데이터베이스:")

    # 7. REST API 프로토콜 명세
    add_h1("7. REST API 인터페이스 프로토콜 명세")
    api_table = doc.add_table(rows=8, cols=4)
    api_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    api_headers = ["메서드", "엔드포인트", "주요 파라미터 (Body)", "기능 설명"]
    for i, h in enumerate(api_headers):
        cell = api_table.rows[0].cells[i]
        set_cell_background(cell, "4F46E5")
        set_cell_margins(cell, 50, 50, 60, 60)
        p = cell.paragraphs[0]
        r = p.add_run(h)
        r.font.name = "맑은 고딕"
        r.font.size = Pt(9.0)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)

    apis_data = [
        ("GET", "/api/user", "None", "사용자 프로필, 레벨, 경험치, 연속 출석일수 조회"),
        ("GET", "/api/curriculum", "None", "6단계 문법 커리큘럼 및 문제 요약 목록 조회"),
        ("GET", "/api/problem/{id}", "None", "문제 상세 정보, 개념 가이드, 스타터 코드 조회"),
        ("POST", "/api/run", "{code: str}", "C 코드를 gcc로 컴파일 후 샌드박스에서 테스트 실행"),
        ("POST", "/api/submit", "{problem_id, code}", "코드 컴파일·채점, 오답노트 자동 등록, 클린코드 팁 반환"),
        ("POST", "/api/ai/clean-code", "{code: str}", "내 C 코드 기반 클린코드 리팩토링 제안"),
        ("GET", "/api/wrong-notes", "None", "오답노트 목록, 비법메모, 정복 여부 조회")
    ]
    for row_idx, data in enumerate(apis_data, 1):
        for col_idx, text in enumerate(data):
            cell = api_table.rows[row_idx].cells[col_idx]
            set_cell_background(cell, "F8FAFC" if row_idx % 2 == 1 else "FFFFFF")
            set_cell_margins(cell, 40, 40, 60, 60)
            p = cell.paragraphs[0]
            r = p.add_run(text)
            r.font.name = "맑은 고딕"
            r.font.size = Pt(8.5)
            r.font.color.rgb = DARK_TEXT

    doc.add_paragraph().paragraph_format.space_after = Pt(12)

    # 8. 기대 효과 및 결론
    add_h1("8. 기대 효과 및 결론")
    add_body("CcleCcle은 10월 17일 2차 회의에서 도출된 5대 핵심 구상(문법 최우선 문제, 단계별 힌트, 오답노트 및 비법메모, 2단계 클린코드 변환, 레벨/스트릭)을 100% 수용하고, 러플(RUR-PLE)과 런타임 트레이서라는 강력한 개념 체득형 미니게임을 탑재함으로써 초중고생 및 독학 입문자에게 최적화된 완성형 AI 코딩 플랫폼으로 구현되었습니다.")

    doc.save(filepath)
    print(f"Document successfully created at: {filepath}")

if __name__ == "__main__":
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CcleCcle_프로젝트_기획안_종합보고서.docx")
    create_plan_document(out_path)
