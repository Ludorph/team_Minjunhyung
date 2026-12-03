# CLAUDE.md — FeedbackCare

중소기업용 고객 피드백 감정 분석 및 대응 지원 시스템 (팀 TeamMinJunhyung, 저장소 `team_Minjunhyung`).
근거 문서: 요구사항 정의서 v1.1 (FR-01~05 필수, EX-01~08 선택, NFR-01~03), 시스템 설계서 v1.1. 모든 문서는 `docs/` 아래 분류 폴더에 있고 색인은 `docs/README.md`.
팀 코딩 규칙 전문은 `docs/coding-rules.md` — 이 파일은 그 요약이며, 다르면 coding-rules.md가 우선이다.

## 실행·검사 명령

| 목적 | 위치 | 명령 |
|---|---|---|
| 백엔드 실행 (:8000, API 문서 /docs) | `backend` | `.venv\Scripts\python -m uvicorn app.main:app --port 8000` |
| 프론트 실행 (:5173, /api → :8000 프록시) | `frontend` | `npm run dev` |
| 테스트 | `backend` | `.venv\Scripts\python -m pytest` |
| Python 스타일 (PEP 8, ruff) | `backend` | `.venv\Scripts\python -m ruff check app tests` |
| 프론트 스타일 (ESLint) | `frontend` | `npm run lint` |
| 프론트 빌드 | `frontend` | `npm run build` |

작업을 끝내기 전에 위 검사 4개(테스트, ruff, lint, build)를 모두 통과시킨다.
DB는 기본이 `backend/feedbackcare.db`(SQLite, 커밋 금지)이고, 배포 환경은 `FEEDBACKCARE_DB_URL`로 PostgreSQL을 쓴다(`postgres://` 주소는 `config.normalize_db_url`이 psycopg 형식으로 바꿈). PostgreSQL 테스트는 `FEEDBACKCARE_TEST_DB_URL`(DB 이름은 `_test`로 끝나야 함, 테이블을 지움)로 같은 pytest를 돌린다. DB 주소·비밀번호는 환경변수로만 다루고 커밋하지 않는다. 환경변수 이름이 틀리면 오류 없이 SQLite로 대체되므로, 서버 시작 로그의 `사용 DB: postgresql`로 연결을 확인한다. 테이블 구조를 바꿨으면 이 파일을 지우고 재시작하면 시드(계정·등급 가중치·주제)와 함께 다시 만들어진다.

## 배포

- 공개 데모는 `Dockerfile`(React 빌드 + FastAPI가 화면·API를 함께 제공) + `render.yaml`(Render, main push 시 자동 재배포). 자세한 절차는 README 7장.
- 배포 환경은 `FEEDBACKCARE_DEMO_DATA=1`로 빈 DB에 가상 피드백 20건을 자동 적재한다 (`business/services/demo_data.py`).
- `app/main.py`에서 화면 연결(`app.mount("/")`)은 반드시 모든 API 라우트 등록 뒤에 둔다.

## 아키텍처 규칙

- 3계층: `backend/app/presentation`(routers·schemas) → `business/services` → `business/{pipeline, analyzers, priority, response, state}` → `persistence`(models·repositories). `infra`는 AI 클라이언트·설정·보안.
- 라우터는 서비스만 호출한다(DB 직접 조회 금지). `persistence`는 `business`를 import하지 않는다.
- 분석은 파이프-필터: `ValidationFilter → CleansingFilter → SentimentFilter → TopicFilter → PriorityFilter` (`business/pipeline/filters.py`). 필터는 `process(ctx)` 하나만 구현한다.
- 외부 AI(Claude API, 공식 `anthropic` SDK, 기본 모델 `claude-haiku-5-5`로 비용 최소화)는 `infra/ai_client.py`의 `AIClient`로만 호출하고 타임아웃 5초·재시도 0회. 실패하면 규칙 기반 분석(`analyzer=RULE`)·템플릿 답변(`is_ai_generated=False`)으로 대체한다 (NFR-03).
- AI 분석은 감정·주제를 한 번의 요청으로 받는다 (`LLMSentimentAnalyzer.analyze_full`, JSON 스키마 구조화 출력). AI 에 보내는 글은 `CleansingFilter`로 전화번호·이메일을 가린 것만 쓴다.
- 테스트는 실제 API 를 부르지 않는다 (`tests/conftest.py`가 키를 비우고, Adapter 테스트는 가짜 SDK 클라이언트를 주입).
- 업로드는 저장까지만 동기로 처리하고 분석은 `BackgroundTasks`로 넘긴다 (업로드 응답 1초, NFR-02). 분석은 작업 여러 개(`FEEDBACKCARE_ANALYSIS_WORKERS`, 기본 8)가 구간을 나눠 동시에 처리하며 작업마다 자기 DB 세션을 쓴다 (`run_analysis_task`).

## 패턴별 코드 위치

| 패턴 | 위치 | 내용 |
|---|---|---|
| Pipe-Filter | `business/pipeline/` | `Filter`, `Pipeline`, `FeedbackContext`, 필터 5개 |
| Strategy | `business/analyzers/` | 감정 분석기 `LLMSentimentAnalyzer` ↔ `RuleBasedSentimentAnalyzer` |
| Strategy | `business/priority/calculator.py` | `PriorityRule` (`WeightedProductRule` 기본, `WeightedSumRule` 대안) |
| Strategy | `business/response/strategies.py` | 답변 톤 `Apology/Guidance/ThanksStrategy`, `StrategySelector` |
| Decorator | `business/priority/decorators.py` | `UrgentTagDecorator`(긴급), `VipTagDecorator`(VIP), `RepeatComplaintTagDecorator`(반복 불만, EX-04: 같은 고객 30일 내 부정 3건 이상, 목록 전체 1회 집계) |
| State | `business/state/feedback_state.py` | `PendingState → InProgressState → DoneState`, 완료 후 재오픈 |
| Adapter | `infra/ai_client.py` | `AIClient`, `ExternalLLMAdapter` (Claude API) |

새 분석기·규칙·톤·태그·상태는 기존 클래스를 고치지 않고 클래스를 추가한다.

## 선택 기능 위치 (EX-04·07·08)

- EX-04 반복 불만 태그: `decorators.py`의 `RepeatComplaintTagDecorator`, 집계는 `FeedbackRepository.repeat_complaint_customer_ids`.
- EX-08 키워드 분석: `analyzers/topic_classifier.py`의 `keyword_counts`(주제 키워드 사전 기준), API `GET /api/dashboard/keywords`, 대시보드 카드.
- EX-07 주간 리포트: `services/report_service.py`, API `GET /api/dashboard/weekly-report(.csv)`, 화면 `pages/WeeklyReport.jsx`. 마지막 날 기준 7일 vs 직전 7일.

## 업무 규칙 (바꾸려면 요구사항 정의서부터 수정)

- **우선순위 (FR-03, AI로 계산 금지):** P = (부정 강도 × 10) × 등급 가중치(VIP 1.5 / REGULAR 1.0 / NEW 0.8 / 미확인 1.0) × (1 + min(경과 시간, 72h) / 72). P ≥ 15 이면 '긴급'. 계산 인자는 `priority_scores`에 저장해 화면에 근거로 표시한다.
- **상태 (FR-05):** PENDING -start→ IN_PROGRESS -complete→ DONE -reopen→ IN_PROGRESS. 그 외 전이는 `InvalidTransitionError`(409). 완료는 확정된 답변 초안이 있어야 가능 (Human-in-the-Loop, FR-04). 모든 전이는 `status_histories`에 기록.
- **AI 결과 표시 (운영계획서 13절):** AI가 만든 감정 분석·답변 초안은 화면에서 `SourceBadge`로 "AI 생성 / 규칙·템플릿 대체"를 표시하고, 담당자가 고친 초안은 "담당자 수정"으로 구분한다.
- 데이터는 가상 피드백만 사용한다 (`data/sample_feedback.csv`). 실제 개인정보 금지.

## 코딩 규칙 요약

- Python: PEP 8 (줄 길이 120, 팀 합의), snake_case / PascalCase / UPPER_SNAKE, 예외는 `...Error`, 공개 함수 타입 힌트 필수, `print` 대신 `logging`.
- 프론트: ESLint recommended + react, 작은따옴표·세미콜론 없음·2칸, `===`만, API 호출은 `src/api/client.js`로만.
- 주석·docstring은 한국어로 "왜"를 쓰고, 패턴 역할 클래스는 docstring에 역할을 적는다.
- 이름은 앱 FeedbackCare, 팀 TeamMinJunhyung, 저장소 `team_Minjunhyung`, 환경변수 `FEEDBACKCARE_*`만 쓴다. 이전 프로젝트명은 코드·파일·화면·문서 어디에도 쓰지 않는다.
- 비밀 정보는 `.env`(커밋 금지)로만.

## Git

- 브랜치 `feature/<요구사항ID>-<설명>` → Pull Request → 상대방 리뷰 → `main`. `main` 직접 push·`--force` 금지.
- 커밋 메시지: `[FR-03] 무엇을 했는지`.

## AI 사용 규칙

- AI가 만든 코드는 사람이 읽고 수정·검증한 뒤 커밋한다.
- 주요 프롬프트·응답 요지·채택/수정/폐기 이유·검증 결과를 주차별 AI 활용 로그에 기록한다.
- 설계나 규칙이 바뀌면 같은 PR에서 이 파일과 `docs/coding-rules.md`, 시스템 설계서를 함께 갱신한다.

## 설계서 v1.1과 코드 이름 대응 (정리 완료: v1.2가 코드 이름을 따른다)

14주차 팀 확인(체크리스트 3번)에서 "설계서를 코드 이름에 맞춘다"로 결정했다. `docs/04_설계/시스템_설계서_v1_2.docx`의 본문은 아래 오른쪽 이름을 쓰고, 그림 안에는 v1.1 표기가 남아 있다. 이 표는 v1.1 문서·그림을 볼 때만 참고한다.

| 설계서 v1.1 | 현재 코드 (v1.2 본문) |
|---|---|
| `api/`, `service/`, `repository/`, `external/` | `presentation/`, `business/services/`, `persistence/`, `infra/` |
| `ResponseState` | `FeedbackState` |
| `Response` (테이블 RESPONSE) | `ResponseDraft` (`response_drafts`) |
| `GuideStrategy`, `DefaultPriorityRule` | `GuidanceStrategy`, `WeightedProductRule` |
| `TaggedResult`, `BaseResult` | `PriorityItem`, `BasePriorityItem` |
| `CollectFilter`, `CleanFilter` | `ValidationFilter`, `CleansingFilter` |
| 완료 상태에서 종료 | 완료 → 재오픈 허용 |
