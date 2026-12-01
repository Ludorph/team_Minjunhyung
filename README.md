# FeedbackCare — 중소기업용 고객 피드백 감정 분석 및 대응 지원 시스템

설계 과제(PBL2)용 **실행 가능한 프로젝트 골격**입니다. 폴더·클래스·테이블 구조는
`PBL2_설계/diagrams` 의 PlantUML 설계(03 도메인, 04 서비스·패턴, 06 패키지, 09 ERD, 10 화면 흐름)를 그대로 따릅니다.
핵심 비즈니스 로직(우선순위 공식, 상태 전이, CSV 검증, 분석 파이프라인)은 실제로 동작하며,
외부 AI 연동은 스텁(Adapter)으로 두고 규칙 기반 분석기/템플릿으로 대체(fallback)합니다.

- Backend: FastAPI + SQLAlchemy 2 + SQLite(로컬 기본) / PostgreSQL(배포 시 `FEEDBACKCARE_DB_URL`)
- Frontend: React (Vite, JS/JSX), axios, 순수 CSS

## 1. 폴더 구조

```
team_Minjunhyung/
├─ data/sample_feedback.csv          # 가상 피드백 20건 (CSV 업로드 테스트용)
├─ backend/
│  ├─ requirements.txt, pytest.ini
│  ├─ app/
│  │  ├─ main.py                     # FastAPI 진입점 (테이블 생성·시드)
│  │  ├─ presentation/               # 표현 계층
│  │  │  ├─ routers/ auth.py, feedbacks.py, drafts.py, dashboard.py
│  │  │  ├─ schemas.py               # pydantic DTO
│  │  │  └─ deps.py                  # DB 세션·현재 사용자 의존성
│  │  ├─ business/                   # 비즈니스 계층
│  │  │  ├─ services/                # feedback/analysis/response/dashboard(+auth) 서비스
│  │  │  ├─ pipeline/                # base.py(Filter, Pipeline, FeedbackContext), filters.py
│  │  │  ├─ analyzers/               # 감정 분석기(LLM/규칙), 주제 분류기
│  │  │  ├─ priority/                # calculator.py, decorators.py
│  │  │  ├─ response/                # strategies.py (답변 전략)
│  │  │  └─ state/                   # feedback_state.py
│  │  ├─ persistence/                # 영속 계층: database.py, models.py, repositories.py, seed.py
│  │  └─ infra/                      # config.py, ai_client.py, security.py
│  └─ tests/                         # pytest
└─ frontend/
   ├─ package.json, vite.config.js (/api → :8000 프록시), index.html
   └─ src/
      ├─ main.jsx, App.jsx (해시 라우팅), router.js, styles.css
      ├─ api/client.js               # axios REST 클라이언트
      ├─ components/                 # Nav, Badges(배지·태그·막대 차트)
      └─ pages/                      # Login, Dashboard, FeedbackList, FeedbackDetail, FeedbackNew, Upload, Accuracy
```

## 2. 3계층 ↔ 폴더 매핑 (06_development_package.puml)

| 계층 | 패키지(설계) | 폴더 | 역할 |
|---|---|---|---|
| 표현 (Presentation) | `presentation (routers, schemas)` | `backend/app/presentation/` + `frontend/` | REST API, 요청/응답 DTO, React SPA |
| 비즈니스 (Business) | `business` → services, pipeline, analyzers, priority, response, state | `backend/app/business/*` | 유스케이스 처리, 분석·우선순위·답변·상태 규칙 |
| 영속 (Persistence) | `persistence (models, repositories)` | `backend/app/persistence/` | ORM 모델(ERD), Repository, 시드 |
| 인프라 (Infra) | `infra (ai_client, config)` | `backend/app/infra/` | 설정, 외부 AI Adapter, 비밀번호 해시 |

의존 방향: presentation → services → (pipeline, response, state, persistence), analyzers/response → infra.

## 3. 디자인 패턴 ↔ 파일 매핑 (04_class_service_patterns.puml)

| 패턴 | 역할 | 클래스 | 파일 |
|---|---|---|---|
| Pipe-Filter | Pipe/데이터 | `FeedbackContext` | `business/pipeline/base.py` |
| | Filter 인터페이스 / 실행기 | `Filter`, `Pipeline` | `business/pipeline/base.py` |
| | ConcreteFilter | `ValidationFilter`, `CleansingFilter`, `SentimentFilter`, `TopicFilter`, `PriorityFilter` | `business/pipeline/filters.py` |
| | 조립·실행 | `AnalysisService` | `business/services/analysis_service.py` |
| Strategy (감정 분석) | Strategy | `SentimentAnalyzer` | `business/analyzers/base.py` |
| | ConcreteStrategy | `LLMSentimentAnalyzer`, `RuleBasedSentimentAnalyzer` | `business/analyzers/llm_analyzer.py`, `rule_based_analyzer.py` |
| Adapter | Target / Adapter | `AIClient`, `ExternalLLMAdapter` | `infra/ai_client.py` |
| Decorator | Component / ConcreteComponent | `PriorityItem`, `BasePriorityItem` | `business/priority/decorators.py` |
| | Decorator / ConcreteDecorator | `TagDecorator`, `UrgentTagDecorator`("긴급"), `VipTagDecorator`("VIP") | `business/priority/decorators.py` |
| Strategy (답변) | Strategy / ConcreteStrategy | `ResponseStrategy`, `ApologyStrategy`, `GuidanceStrategy`, `ThanksStrategy` | `business/response/strategies.py` |
| | 선택기 / 사용처 | `StrategySelector`, `ResponseService` | `business/response/strategies.py`, `business/services/response_service.py` |
| State | State / ConcreteState | `FeedbackState`, `PendingState`, `InProgressState`, `DoneState` | `business/state/feedback_state.py` |
| | Context | `Feedback` (status 컬럼) | `persistence/models.py` |

## 4. 핵심 비즈니스 규칙

- **우선순위** `P = (negIntensity × 10) × gradeWeight × timeWeight` (`business/priority/calculator.py`)
  - negIntensity: 감정이 NEGATIVE일 때 강도(0~1), 아니면 0
  - gradeWeight: `grade_weights` 테이블 (VIP 1.5, REGULAR 1.0, NEW 0.8, 미지정·알 수 없음 1.0)
  - timeWeight: `1 + min(경과시간, 72)/72` (1.0~2.0) → 최대 P = 30
  - P ≥ 15 → `UrgentTagDecorator`("긴급"), VIP 고객 → `VipTagDecorator`("VIP")
  - 예) 강도 0.9, VIP, 24시간 → 9 × 1.5 × 1.333 = **18.0 → 긴급**
- **상태 전이**: 미처리(PENDING) –start→ 처리중(IN_PROGRESS) –complete→ 완료(DONE) –reopen→ 처리중.
  그 외 전이는 `InvalidTransitionError`(API 409). complete 는 확정된 답변 초안이 있어야 하며, 모든 전이는 `status_histories` 에 기록됩니다.
- **CSV 업로드** (`POST /api/feedbacks/upload`): 확장자·인코딩·헤더(`customer_name,grade,source,written_at,content`) 오류 → 400 + 메시지.
  행 단위 오류(등급/출처/날짜/내용 누락)는 `error_rows` 로 집계하고 정상 행만 저장 → **202 + batch_id** 응답 후 `BackgroundTasks` 로 분석.
- **생성형 AI (Claude API)**: `ExternalLLMAdapter`(Adapter)가 Anthropic 공식 Python SDK로 Claude를 호출합니다.
  감정·주제는 한 번의 요청으로 구조화 출력(JSON 스키마)을 받아 판정하고(FR-02), 답변 초안은 톤별 지시로 생성합니다(FR-04).
  AI 에 보내기 전에 전화번호·이메일을 가립니다. 우선순위 점수는 AI 가 아니라 산식(FR-03)으로 계산합니다.
- **AI 대체 경로 (NFR-03)**: 키가 없거나 5초 타임아웃·요청 한도·거절·형식 오류가 나면 `AIClientError` 가 발생하고,
  `SentimentFilter` 는 `RuleBasedSentimentAnalyzer`(한국어 감성 사전)+키워드 주제 분류로, `ResponseStrategy` 는 템플릿으로 대체합니다.
- **시드** (앱 시작 시, 멱등): grade_weights, topics(품질·배송·가격·서비스·기타), 사용자 `agent1/agent1234`(AGENT), `admin1/admin1234`(ADMIN)

> **인증은 과제용 스텁입니다.** 비밀번호는 `hashlib.sha256`(고정 salt)로 해시하고, 로그인 시 무작위 토큰을 서버 메모리에 보관합니다
> (서버 재시작 시 재로그인 필요). 운영 시 bcrypt/argon2 + JWT 등으로 교체해야 합니다.

## 5. 주요 API

| 메서드 | 경로 | 화면 |
|---|---|---|
| POST | `/api/auth/login`, GET `/api/auth/me` | S01 |
| GET | `/api/dashboard/summary` (감정·주제·상태별 건수, 긴급 건수, 일별 추이) | S02 |
| GET | `/api/feedbacks?status=&sentiment=&topic=&date_from=&date_to=&urgent=` (우선순위 내림차순) | S03 |
| GET | `/api/feedbacks/{id}`, PATCH `/api/feedbacks/{id}/status` `{action}`, POST `/api/feedbacks/{id}/analyze` | S04 |
| POST | `/api/feedbacks/{id}/drafts`, PATCH `/api/drafts/{id}`, PATCH `/api/drafts/{id}/confirm` | S04 |
| POST | `/api/feedbacks` | S05 |
| POST | `/api/feedbacks/upload`, GET `/api/feedbacks/batches/{id}` | S06 |
| PUT | `/api/feedbacks/{id}/gold-label`, GET `/api/dashboard/accuracy` (관리자) | S07 |

전체 명세는 서버 실행 후 http://127.0.0.1:8000/docs 에서 확인할 수 있습니다.

## 6. 실행 방법

### Backend (Python 3.12+; 3.14 확인)
```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate
pip install -r requirements.txt

uvicorn app.main:app --reload --port 8000   # http://127.0.0.1:8000/docs
pytest                                       # 테스트
```
DB 파일은 `backend/feedbackcare.db` 에 생성됩니다(삭제하면 초기화). 환경변수:
`FEEDBACKCARE_DB_URL`, `FEEDBACKCARE_AI_API_KEY`(Claude API 키), `FEEDBACKCARE_AI_MODEL`(기본 `claude-haiku-5-5`, 비용 최소화),
`FEEDBACKCARE_AI_EFFORT`(기본 `low`), `FEEDBACKCARE_AI_TIMEOUT`(기본 5초), `FEEDBACKCARE_ANALYSIS_WORKERS`(일괄 분석 동시 작업 수, 기본 8).
로컬에서는 `backend/.env.example` 을 프로젝트 최상위(또는 `backend/`)의 `.env` 로 복사해 키를 넣으면 됩니다 (`.env` 는 커밋 금지).

### Frontend (Node 18+)
```bash
cd frontend
npm install
npm run dev      # http://localhost:5173  (/api 는 :8000 으로 프록시)
npm run build    # dist/ 생성
```

### 빠른 확인 순서
1. 백엔드·프론트엔드 실행 → `agent1 / agent1234` 로그인
2. CSV 업로드 화면에서 `data/sample_feedback.csv` 업로드 → 목록에서 우선순위·긴급/VIP 태그 확인
3. 상세 화면에서 초안 생성 → 확정 → 상태 변경(처리 시작 → 완료)
4. `admin1` 로 로그인하면 정확도 검증(S07) 메뉴에서 정답 라벨 입력·일치율 확인

## 7. 공개 배포 (외부 사용자가 링크로 접속)

배포 서버는 컨테이너 하나로 동작한다. `Dockerfile`이 React 화면을 빌드하고, FastAPI 서버가 API(`/api`)와 빌드된 화면(`/`)을 함께 제공한다. 그래서 주소 하나로 화면과 API를 모두 쓴다.

| 파일 | 역할 |
|---|---|
| `Dockerfile` | 1단계 React 빌드 → 2단계 Python 3.12 + FastAPI, `PORT` 환경변수로 실행 |
| `render.yaml` | Render 배포 설정 (무료 플랜, main 브랜치 push 시 자동 재배포, 상태 확인 `/api/health`) |
| `.dockerignore` | 가상환경·node_modules·DB·.env·docs 제외 |

환경변수
- `FEEDBACKCARE_DEMO_DATA=1`: DB가 비어 있으면 `data/sample_feedback.csv` 20건을 넣고 분석한다. 작성일은 적재 시각 기준 최근으로 옮겨 우선순위의 시간 가중치가 자연스럽게 나온다.
- `FEEDBACKCARE_AI_API_KEY`: Claude API 키. Render 대시보드 → feedbackcare → Environment 에서 직접 입력한다 (저장소에 넣지 않는다). 비워 두면 규칙 기반·템플릿으로 동작한다.

Render로 배포하는 순서
1. https://render.com 에 GitHub 계정으로 가입·로그인한다.
2. **New → Blueprint** → 저장소 `team_Minjunhyung` 연결 → `render.yaml`을 읽어 서비스 `feedbackcare`가 만들어진다 → **Apply**.
3. 빌드가 끝나면 `https://feedbackcare-xxxx.onrender.com` 형태의 주소가 생긴다. 이 주소가 외부 공개 링크다.

주의
- 무료 플랜은 15분 동안 접속이 없으면 잠들고, 다음 접속 때 깨어나는 데 30초~1분이 걸린다. 시연 직전에 한 번 열어 둔다.
- `FEEDBACKCARE_DB_URL`을 비워 두면 컨테이너 안의 SQLite 파일을 쓰며, 이 파일은 재배포·재시작 때 초기화된다(시연 데이터는 데모 데이터로 다시 채워진다). 데이터를 보존하려면 아래 "PostgreSQL 연결"을 쓴다.
- 공개 주소에서는 누구나 테스트 계정(`seed.py`)으로 로그인할 수 있다. 실제 개인정보는 절대 넣지 않는다 (가상 데이터만).

PostgreSQL 연결 (데이터 보존, 시연·운영용)
1. Render **New → PostgreSQL**로 DB를 만든다. 웹 서비스(feedbackcare)와 **같은 지역**으로 해야 응답이 느려지지 않는다. 무료 DB는 만료 정책이 있으니 생성 화면의 만료일을 확인한다.
2. DB 페이지의 **Internal Database URL**을 복사해 웹 서비스 → Environment의 `FEEDBACKCARE_DB_URL`에 붙여 넣는다 (저장소·대화·문서에 붙이지 않는다). `postgres://`로 시작해도 서버가 `postgresql+psycopg://`로 바꿔 쓴다.
3. 저장하면 재배포되고, 시작할 때 테이블 12개와 시드(계정·등급 가중치·주제)가 자동 생성된다. `FEEDBACKCARE_DEMO_DATA=1`이면 **DB가 비어 있을 때만** 가상 피드백 20건을 넣는다. 데이터가 남아 있는 DB는 다시 채우지 않으므로, 시연 직전에 초기화하려면 업로드 화면에서 `data/sample_feedback.csv`를 다시 올린다.
4. 로컬에서 PostgreSQL로 테스트: `FEEDBACKCARE_TEST_DB_URL=postgresql://사용자:비밀번호@localhost:5432/feedbackcare_test` (DB 이름은 `_test`로 끝나야 하며, 테스트가 테이블을 지운다) 를 설정하고 `pytest`를 실행한다. 성능은 `python -m scripts.measure_performance --db-url <같은 주소>`로 잰다.

로컬에서 배포 구성 확인 (서버 하나로 화면+API)
```bash
cd frontend && npm run build && cd ../backend
FEEDBACKCARE_DEMO_DATA=1 .venv/Scripts/python -m uvicorn app.main:app --port 8001   # http://localhost:8001
```
