# 진단과 학습 콘텐츠 발행

[현재 발행 목록](manifest.json)은 [진단지 v5](placement/licensed-v5.json), 초급 빈칸 프로젝트 4개와 중급 함수 프로젝트 4개를 지정합니다. Exercism problem-specifications와 Rosetta Code에서 과제를 선별해 한국어로 각색했습니다. 진단 0~1점은 다트 점수판, 2점은 게임 점수 기록판, 3점은 제곱합으로 시작합니다. 제곱합을 마친 학습자는 다음 배정에서 해밍 거리 함수 평가를 거쳐 중급에 진입합니다.

각 프로젝트와 진단 문항의 `attribution`에는 출처명, 원제, 고정 원문 링크와 판본, 라이선스명과 링크, 배포본 고지 경로, 각색 내용을 기록합니다. Exercism 문항에는 [MIT 저작권·허가 고지](../frontend/static/licenses/exercism-mit.txt)를 동봉합니다. Rosetta Code 문항은 원저자와 판본 이력, GFDL 1.2 전문을 포함한 [편집 가능한 한국어 학습지](../frontend/static/licenses/rosetta-worksheets.txt)와 함께 배포합니다. 해당 문항의 학생용 내용을 수정하면 함께 배포하는 학습지와 이력도 갱신합니다.

## 새 버전 발행하기

1. 기존 프로젝트 JSON을 복사합니다. 같은 프로젝트를 개정하면 `slug`를 유지하고 `version`을 올립니다. 새 프로젝트는 새 `slug`와 버전 1로 시작합니다. 단계마다 완성 코드, 학습 설명, 힌트, 문항, 정답과 평가할 주개념의 `conceptId`를 채웁니다. 실제 수업용 자료에는 `isSample`을 `false`로 설정합니다.
2. 진단지 JSON을 새 버전으로 복사합니다. 문항을 바꾸거나 한 수준의 배정 대상만 바꿔도 진단지 `version`을 올립니다. `bands`에서 각 수준이 참조하는 `projectSlug`와 `projectVersion`을 지정합니다.
3. `manifest.json`의 `placementForm`을 새 진단지 경로로 바꿉니다. `projects`에는 그 진단지가 참조한 세 파일을 넣습니다. 추가 연습 파일은 `practiceProjects`에 넣습니다. `candidates`에는 각 수준에서 시작할 수 있는 프로젝트의 `projectSlug`, `projectVersion`을 나열합니다. 추천 후보만 바꾸는 경우 기존 진단지 버전을 유지할 수 있습니다. 모든 경로는 manifest가 있는 디렉터리를 기준으로 작성합니다.
4. 저장소 루트에서 다음 명령으로 검사합니다. Python 표준 라이브러리만 사용하며 DB 연결과 계정 설정 없이 실행할 수 있습니다.

   ```sh
   python backend/migrations/provision_demo.py --check
   ```

5. 검수를 마친 JSON 파일과 manifest를 함께 배포합니다. 기존 배포 절차가 매번 JSON을 발행합니다. 다른 manifest를 시험할 때는 검사와 발행 명령에 같은 `--manifest 경로`를 지정합니다. 로컬 발행에 필요한 환경과 실행 명령은 [DB 준비 안내](../backend/migrations/README.md)에 있습니다.

예를 들어 장보기 프로젝트의 힌트만 고치려면 버전 3 파일을 복사해 프로젝트 버전을 4로 올립니다. 새 진단지의 basic 행과 manifest의 장보기 추천 후보에 `"projectVersion": 4`를 넣고 파일 경로를 갱신합니다. 이미 배정된 학습자는 이전 버전의 단계와 진도를 이어갑니다.

## 개념과 추천 자료 작성하기

서술형이 필요한 단계에는 `explanation`을 추가합니다. `id`는 같은 프로젝트의 다른 문항과 겹치지 않아야 합니다. `prompt`는 학습자에게 보이는 질문입니다. `rubric`에는 정수 `version`과 `criteria`를 넣고, 각 기준의 `id`, `title`, `description`, `maxPoints`를 채웁니다. 기준은 1~8개, 기준별 배점은 1~100점입니다. 기준을 개정할 때는 기준표와 프로젝트의 버전을 올립니다. [서술형이 추가된 용돈 프로젝트](projects/sample-pocket-money-v2.json)

- [개념 사전](concepts.json)의 `concepts`에는 안정적인 영문 `id`, 단어장에 표시할 한국어 `title`과 `description`을 넣습니다. 정의의 표현을 다듬을 수 있습니다. 의미가 달라지는 개념에는 새 ID를 부여합니다.
- 단계의 `concept`에는 그 예제에 맞는 설명을 쓰고, `conceptId`에는 퀴즈가 주로 평가하는 개념 하나를 지정합니다. 동일 개념을 평가하는 다른 프로젝트에서도 같은 ID를 사용합니다. 예를 들어 장보기의 `append-item`과 재생 목록의 `queue-order`는 모두 `list-update`입니다. [장보기 예제](projects/sample-market-list-v3.json) · [재생 목록 예제](projects/sample-playlist-add-v1.json)
- 발행 후에는 프로젝트 버전·단계·문항과 주개념의 연결이 고정됩니다. 이전 M2·M3 콘텐츠는 `legacyMappings`에 프로젝트 버전, 단계 ID, 퀴즈 ID와 개념 ID를 기록합니다. 기본 사전은 이미 배포된 모든 샘플 버전을 포함합니다. 별도로 발행했던 M3 자료가 있는 설치에서는 그 버전의 실제 문항에 맞는 매핑을 추가하면 업그레이드할 수 있습니다.
- 추천 후보는 `beginner`, `basic`, `intermediate`별로 지정합니다. 한 릴리스에서 같은 프로젝트의 배정 수준과 추천 수준은 일치해야 합니다. 한 수준에서는 같은 프로젝트의 한 버전만 후보로 활성화합니다. 연습 자료가 준비될 때까지 한 수준 또는 모든 수준의 후보 배열을 `[]`로 둘 수 있습니다. 모든 후보를 비울 때는 `practiceProjects`도 `[]`로 둡니다. 시작할 새 후보가 없으면 학습자는 기존 프로젝트의 단계로 이어가거나 복습할 수 있습니다.
- 프로젝트에서 연습할 개념은 단계들의 `conceptId`로 결정됩니다. 샘플 basic 과정은 리스트 추가와 길이에 각 두 문항을 제공하고, 재생 목록과 팀 명단의 연습 프로젝트가 각 개념을 따로 다룹니다.
- M3 manifest로 발행하던 설치는 기존 `placementForm`, `projects`에 `concepts`, `practiceProjects`, `candidates`를 추가합니다. 같은 프로젝트를 진단 배정과 추천에 함께 쓸 때 파일은 `projects`에 한 번만 등록하고 `candidates`에서 해당 버전을 참조합니다.

## 문항과 채점 규칙

- **프로젝트**에는 `slug`, `version`, `title`, `isSample`, `steps`가 필요합니다. 배열 순서가 학습 순서입니다. 새 단계는 `id`, `title`, `code`, `concept`, `conceptId`, `hint`, `quiz`를 가집니다. 코드는 화면에 표시할 텍스트입니다.
- **프로젝트 퀴즈**에는 `id`, `kind`, `prompt`, `answer`가 필요합니다. `choice`의 `choices`는 선택지 배열이고 정답은 0부터 시작하는 번호입니다. `blank`는 정답 문자열을 지정하고 `choices`는 생략합니다. `order`의 `choices`는 화면에 섞어서 제시할 코드 줄이고 정답은 모든 줄 번호를 한 번씩 사용한 배열입니다. [장보기 목록 예제](projects/sample-market-list-v1.json)
- **다음 배정용 프로젝트**에는 `nextLevel`을 명시합니다. `BEGINNER`의 첫 단계에는 코드 빈칸(`blank`), `INTERMEDIATE`의 첫 단계에는 함수 작성(`function`)을 둡니다. 이어지는 단계는 같은 유형의 과제나 객관식 확인 문항을 사용할 수 있습니다. 기존 프로젝트를 다음 배정용으로 개정할 때는 새 버전으로 발행합니다.
- **함수 작성 문항**의 `signature`는 함수 선언 한 줄입니다. `answer`에는 기준 구현을, `tests`에는 리터럴 인수와 기댓값을 비교하는 `assert` 구문을 넣습니다. 발행기는 기준 구현이 모든 테스트를 통과하는지 검사합니다. 학습자는 선언과 `pass`로 구성된 시작 코드에서 답을 작성합니다. 제한된 파이썬 해석기로 모든 테스트를 통과하면 해당 단계가 완료됩니다. [배송비 계산 함수 예제](projects/sample-delivery-fee-v1.json)
- **진단**의 `questions`는 객관식 배열입니다. 각 문항에 `id`, `prompt`, `choices`, `correctIndex`를 넣습니다. 한 문항당 1점입니다. `bands`에는 `beginner`, `basic`, `intermediate` 순서로 서로 다른 세 프로젝트 버전을 연결합니다. 첫 `minScore`는 0이고 이후 경계는 문항 수 이하에서 엄격히 증가해야 합니다. 샘플에서는 0~1점, 2점, 3점으로 나뉩니다. [진단지 예제](placement/sample-v1.json)
- **식별자**는 영문 소문자로 시작하고 소문자·숫자 사이를 하이픈으로 구분할 수 있습니다. 최대 64자입니다. 프로젝트 안의 단계 ID와 퀴즈 ID, 진단지 안의 문항 ID는 각각 고유해야 합니다. 버전은 1 이상의 정수입니다. 문서당 최대 1 MiB, 프로젝트당 최대 100단계, 진단당 2~100문항, 선택지 2~100개, 빈칸 정답은 최대 255자입니다.

발행기는 같은 버전의 내용 변경을 거부합니다. 공백 들여쓰기와 JSON 객체의 키 순서는 자유롭게 바꿀 수 있습니다. 진단·프로젝트 등록, 개념 매핑, 활성 진단과 추천 후보 교체는 한 트랜잭션에서 처리합니다. 이전 M4 manifest를 다시 배포하면 해당 릴리스의 진단과 추천 후보가 활성화됩니다. 과거 버전의 개념 매핑과 저장된 학습 기록은 계속 조회할 수 있습니다.

새 버전은 배포 후 처음 진단을 여는 학습자에게 적용됩니다. 이전 샘플 진단을 열어 둔 학습자는 원래 문항으로 채점받고, 첫 배정 시 같은 수준에 해당하는 현재 프로젝트를 받습니다. 이미 제출한 진단과 시작한 프로젝트는 원래 판본으로 조회됩니다. [이전 샘플 발행 목록](manifest-sample-v4.json)은 버전 간 호환성 검증에 사용합니다.

## 기존 데모

기존 `demo` 계정의 [점심값 계산기 버전 1](projects/lunch-total-v1.sql)은 첫 시연용 프로젝트입니다. 이 계정의 배정과 기록은 계속 유지됩니다.
