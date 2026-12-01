-- FeedbackCare 초기 데이터 (등급 가중치, 주제, 과제용 테스트 계정)
-- backend/app/persistence/seed.py 와 같은 값이다. 앱은 시작할 때 비어 있으면 자동으로 넣는다.
-- 계정은 과제 시연용 테스트 계정이며 비밀번호는 해시(SHA-256+고정 salt)로만 들어 있다. 운영에서는 쓰지 않는다.

-- 등급 가중치 (FR-03)
INSERT INTO grade_weights (grade, weight) VALUES ('VIP', 1.5) ON CONFLICT DO NOTHING;
INSERT INTO grade_weights (grade, weight) VALUES ('REGULAR', 1.0) ON CONFLICT DO NOTHING;
INSERT INTO grade_weights (grade, weight) VALUES ('NEW', 0.8) ON CONFLICT DO NOTHING;

-- 주제 (FR-02)
INSERT INTO topics (name) VALUES ('품질') ON CONFLICT DO NOTHING;
INSERT INTO topics (name) VALUES ('배송') ON CONFLICT DO NOTHING;
INSERT INTO topics (name) VALUES ('가격') ON CONFLICT DO NOTHING;
INSERT INTO topics (name) VALUES ('서비스') ON CONFLICT DO NOTHING;
INSERT INTO topics (name) VALUES ('기타') ON CONFLICT DO NOTHING;

-- 테스트 계정 (UC-00 로그인)
INSERT INTO users (login_id, password_hash, name, role) VALUES ('agent1', '5cffc75f7b7218ee957c627a6f909779d11369c0ca41f5069206df9accc93efc', '상담원1', 'AGENT') ON CONFLICT DO NOTHING;
INSERT INTO users (login_id, password_hash, name, role) VALUES ('admin1', '85176bd77b9305a33f38b34d49c40cce8afd583121c7718fe93df6765b4a6677', '관리자1', 'ADMIN') ON CONFLICT DO NOTHING;
