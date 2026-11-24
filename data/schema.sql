-- FeedbackCare DB 스키마 (SQLite). SQLAlchemy 모델(backend/app/persistence/models.py)에서 추출.
-- 서버 시작 시 init_db()가 테이블을 만들고 계정·등급 가중치·주제를 시드한다.

CREATE TABLE grade_weights (
	grade VARCHAR(10) NOT NULL, 
	weight NUMERIC(3, 2) NOT NULL, 
	PRIMARY KEY (grade)
);

CREATE TABLE topics (
	id INTEGER NOT NULL, 
	name VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE users (
	id INTEGER NOT NULL, 
	login_id VARCHAR(50) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	role VARCHAR(10) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (login_id)
);

CREATE TABLE customers (
	id INTEGER NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	grade VARCHAR(10) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(grade) REFERENCES grade_weights (grade)
);

CREATE TABLE upload_batches (
	id INTEGER NOT NULL, 
	file_name VARCHAR(255) NOT NULL, 
	total_rows INTEGER NOT NULL, 
	error_rows INTEGER NOT NULL, 
	uploaded_by INTEGER NOT NULL, 
	uploaded_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(uploaded_by) REFERENCES users (id)
);

CREATE TABLE feedbacks (
	id INTEGER NOT NULL, 
	customer_id INTEGER, 
	batch_id INTEGER, 
	content TEXT NOT NULL, 
	source VARCHAR(10) NOT NULL, 
	written_at DATETIME NOT NULL, 
	status VARCHAR(12) NOT NULL, 
	created_at DATETIME NOT NULL, 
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
	calculated_at DATETIME NOT NULL, 
	PRIMARY KEY (feedback_id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id)
);

CREATE TABLE response_drafts (
	id INTEGER NOT NULL, 
	feedback_id INTEGER NOT NULL, 
	strategy VARCHAR(12) NOT NULL, 
	draft_content TEXT NOT NULL, 
	final_content TEXT, 
	is_ai_generated BOOLEAN NOT NULL, 
	confirmed BOOLEAN NOT NULL, 
	confirmed_by INTEGER, 
	created_at DATETIME NOT NULL, 
	confirmed_at DATETIME, 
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
	analyzed_at DATETIME NOT NULL, 
	PRIMARY KEY (feedback_id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id)
);

CREATE TABLE status_histories (
	id INTEGER NOT NULL, 
	feedback_id INTEGER NOT NULL, 
	from_status VARCHAR(12) NOT NULL, 
	to_status VARCHAR(12) NOT NULL, 
	changed_by INTEGER NOT NULL, 
	changed_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(feedback_id) REFERENCES feedbacks (id), 
	FOREIGN KEY(changed_by) REFERENCES users (id)
);
