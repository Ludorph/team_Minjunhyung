-- FeedbackCare 데이터베이스 스키마 (PostgreSQL)
-- backend/app/persistence/models.py 에서 자동 생성했다. 직접 고치지 말고 models.py 를 고친 뒤 다시 생성한다.
-- 앱은 시작할 때 SQLAlchemy 가 같은 구조의 테이블을 스스로 만들므로(create_all), 이 파일은 제출·검토·수동 설치용이다.
-- 테이블 12개 (외래키 의존 순서)

CREATE TABLE grade_weights (
	grade VARCHAR(10) NOT NULL, 
	weight NUMERIC(3, 2) NOT NULL, 
	PRIMARY KEY (grade)
);

CREATE TABLE topics (
	id SERIAL NOT NULL, 
	name VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	login_id VARCHAR(50) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	role VARCHAR(10) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (login_id)
);

CREATE TABLE customers (
	id SERIAL NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	grade VARCHAR(10) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(grade) REFERENCES grade_weights (grade)
);

CREATE TABLE upload_batches (
	id SERIAL NOT NULL, 
	file_name VARCHAR(255) NOT NULL, 
	total_rows INTEGER NOT NULL, 
	error_rows INTEGER NOT NULL, 
	uploaded_by INTEGER NOT NULL, 
	uploaded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(uploaded_by) REFERENCES users (id)
);

CREATE TABLE feedbacks (
	id SERIAL NOT NULL, 
	customer_id INTEGER, 
	batch_id INTEGER, 
	content TEXT NOT NULL, 
	source VARCHAR(10) NOT NULL, 
	written_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	status VARCHAR(12) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id), 
	FOREIGN KEY(batch_id) REFERENCES upload_batches (id)
);

CREATE TABLE feedback_topics (
	feedback_id INTEGER NOT NULL, 
	topic_id INTEGER NOT NULL, 
	score NUMERIC(3, 2), 
	PRIMARY KEY (feedback_id, topic_id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id), 
	FOREIGN KEY(topic_id) REFERENCES topics (id)
);

CREATE TABLE gold_labels (
	feedback_id INTEGER NOT NULL, 
	label VARCHAR(10) NOT NULL, 
	topic VARCHAR(20) NOT NULL, 
	labeled_by INTEGER NOT NULL, 
	PRIMARY KEY (feedback_id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id), 
	FOREIGN KEY(labeled_by) REFERENCES users (id)
);

CREATE TABLE priority_scores (
	feedback_id INTEGER NOT NULL, 
	score NUMERIC(5, 2) NOT NULL, 
	neg_intensity NUMERIC(3, 2) NOT NULL, 
	grade_weight NUMERIC(3, 2) NOT NULL, 
	time_weight NUMERIC(3, 2) NOT NULL, 
	is_urgent BOOLEAN NOT NULL, 
	calculated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (feedback_id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id)
);

CREATE TABLE response_drafts (
	id SERIAL NOT NULL, 
	feedback_id INTEGER NOT NULL, 
	strategy VARCHAR(12) NOT NULL, 
	draft_content TEXT NOT NULL, 
	final_content TEXT, 
	is_ai_generated BOOLEAN NOT NULL, 
	confirmed BOOLEAN NOT NULL, 
	confirmed_by INTEGER, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	confirmed_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id), 
	FOREIGN KEY(confirmed_by) REFERENCES users (id)
);

CREATE TABLE sentiment_results (
	feedback_id INTEGER NOT NULL, 
	label VARCHAR(10) NOT NULL, 
	intensity NUMERIC(3, 2) NOT NULL, 
	confidence NUMERIC(3, 2) NOT NULL, 
	analyzer VARCHAR(10) NOT NULL, 
	analyzed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (feedback_id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id)
);

CREATE TABLE status_histories (
	id SERIAL NOT NULL, 
	feedback_id INTEGER NOT NULL, 
	from_status VARCHAR(12) NOT NULL, 
	to_status VARCHAR(12) NOT NULL, 
	changed_by INTEGER NOT NULL, 
	changed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id), 
	FOREIGN KEY(changed_by) REFERENCES users (id)
);
