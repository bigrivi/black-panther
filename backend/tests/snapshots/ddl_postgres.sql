CREATE TABLE department (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	sort INTEGER, 
	leader VARCHAR, 
	parent_id BIGINT, 
	path VARCHAR, 
	PRIMARY KEY (id), 
	FOREIGN KEY(parent_id) REFERENCES department (id)
)

CREATE TABLE enum (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	key VARCHAR NOT NULL, 
	description VARCHAR, 
	PRIMARY KEY (id)
)

CREATE TABLE parameter (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	key VARCHAR NOT NULL, 
	value VARCHAR NOT NULL, 
	description VARCHAR, 
	is_system BOOLEAN DEFAULT true, 
	PRIMARY KEY (id)
)

CREATE TABLE position (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	code VARCHAR NOT NULL, 
	description VARCHAR, 
	PRIMARY KEY (id)
)

CREATE TABLE resource (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	key VARCHAR NOT NULL, 
	description VARCHAR, 
	PRIMARY KEY (id)
)

CREATE TABLE role (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	code VARCHAR, 
	description VARCHAR, 
	PRIMARY KEY (id)
)

CREATE TABLE sys_audit_log (
	trace_id VARCHAR, 
	entity VARCHAR NOT NULL, 
	entity_id BIGINT, 
	action VARCHAR NOT NULL, 
	actor_id BIGINT, 
	actor_name VARCHAR, 
	actor_type VARCHAR NOT NULL, 
	token_name VARCHAR, 
	changes JSONB, 
	id BIGSERIAL NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
)

CREATE TABLE sys_job (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	job_id VARCHAR NOT NULL, 
	trigger_type VARCHAR NOT NULL, 
	trigger_args VARCHAR NOT NULL, 
	enabled BOOLEAN DEFAULT true NOT NULL, 
	last_run_at TIMESTAMP WITHOUT TIME ZONE, 
	last_status VARCHAR, 
	PRIMARY KEY (id)
)

CREATE TABLE sys_job_log (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	job_id VARCHAR NOT NULL, 
	started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	ended_at TIMESTAMP WITHOUT TIME ZONE, 
	status VARCHAR NOT NULL, 
	error VARCHAR, 
	trace_id VARCHAR, 
	PRIMARY KEY (id)
)

CREATE TABLE webhook (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	url VARCHAR NOT NULL, 
	secret VARCHAR NOT NULL, 
	events JSONB, 
	PRIMARY KEY (id)
)

CREATE TABLE action (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	resource_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(resource_id) REFERENCES resource (id)
)

CREATE TABLE enum_item (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	value VARCHAR NOT NULL, 
	sort INTEGER NOT NULL, 
	description VARCHAR, 
	enum_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(enum_id) REFERENCES enum (id)
)

CREATE TABLE toy (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	text1 VARCHAR NOT NULL, 
	text2 VARCHAR NOT NULL, 
	textarea1 VARCHAR, 
	switch1 BOOLEAN, 
	checkbox1 BOOLEAN, 
	select1 SMALLINT, 
	department_id BIGINT, 
	position_id BIGINT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(department_id) REFERENCES department (id), 
	FOREIGN KEY(position_id) REFERENCES position (id)
)

CREATE TABLE webhook_delivery (
	webhook_id BIGINT NOT NULL, 
	event VARCHAR NOT NULL, 
	status_code INTEGER, 
	attempt INTEGER NOT NULL, 
	error VARCHAR, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(webhook_id) REFERENCES webhook (id)
)

CREATE TABLE role_action_link (
	id BIGSERIAL NOT NULL, 
	role_id BIGINT, 
	action_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(role_id) REFERENCES role (id), 
	FOREIGN KEY(action_id) REFERENCES action (id)
)

CREATE TABLE toy_detail (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	text1 VARCHAR NOT NULL, 
	text2 VARCHAR NOT NULL, 
	switch1 BOOLEAN, 
	checkbox1 BOOLEAN, 
	select1 SMALLINT, 
	toy_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(toy_id) REFERENCES toy (id)
)

CREATE TABLE toy_role_link (
	id BIGSERIAL NOT NULL, 
	toy_id BIGINT, 
	role_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(toy_id) REFERENCES toy (id), 
	FOREIGN KEY(role_id) REFERENCES role (id)
)

CREATE TABLE "user" (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	is_active BOOLEAN, 
	is_superuser BOOLEAN, 
	login_name VARCHAR NOT NULL, 
	user_name VARCHAR NOT NULL, 
	email VARCHAR, 
	phone VARCHAR, 
	avatar_id BIGINT, 
	department_id BIGINT, 
	gender_id BIGINT, 
	password VARCHAR NOT NULL, 
	last_ip VARCHAR, 
	last_login_date TIMESTAMP WITHOUT TIME ZONE, 
	num_error_login INTEGER, 
	last_error_login TIMESTAMP WITHOUT TIME ZONE, 
	last_pwd_modify_date TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(department_id) REFERENCES department (id), 
	FOREIGN KEY(gender_id) REFERENCES enum_item (id)
)

CREATE TABLE api_token (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	user_id BIGINT NOT NULL, 
	name VARCHAR NOT NULL, 
	prefix VARCHAR NOT NULL, 
	token_hash VARCHAR NOT NULL, 
	expires_at TIMESTAMP WITHOUT TIME ZONE, 
	last_used_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES "user" (id)
)

CREATE TABLE attachment_file (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	size INTEGER, 
	extension VARCHAR, 
	mime_type VARCHAR, 
	path VARCHAR, 
	author_id BIGINT, 
	is_used BOOLEAN DEFAULT false, 
	PRIMARY KEY (id), 
	FOREIGN KEY(author_id) REFERENCES "user" (id)
)

CREATE TABLE sys_login_log (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	trace_id VARCHAR NOT NULL, 
	user_name VARCHAR, 
	user_id BIGINT, 
	ip VARCHAR NOT NULL, 
	user_agent VARCHAR NOT NULL, 
	os VARCHAR, 
	browser VARCHAR, 
	device VARCHAR, 
	msg VARCHAR, 
	login_time TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	status INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES "user" (id)
)

CREATE TABLE sys_operation_log (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	trace_id VARCHAR NOT NULL, 
	user_name VARCHAR, 
	user_id BIGINT, 
	actor_type VARCHAR NOT NULL, 
	token_name VARCHAR, 
	method VARCHAR NOT NULL, 
	title VARCHAR, 
	path VARCHAR NOT NULL, 
	ip VARCHAR NOT NULL, 
	user_agent VARCHAR NOT NULL, 
	os VARCHAR, 
	browser VARCHAR, 
	device VARCHAR, 
	operation_desc VARCHAR(255), 
	operation_type SMALLINT, 
	target VARCHAR(255), 
	args JSONB, 
	code VARCHAR NOT NULL, 
	msg VARCHAR, 
	cost_time FLOAT NOT NULL, 
	operation_time TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	status INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES "user" (id)
)

CREATE TABLE user_position_link (
	id BIGSERIAL NOT NULL, 
	user_id BIGINT, 
	position_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES "user" (id), 
	FOREIGN KEY(position_id) REFERENCES position (id)
)

CREATE TABLE user_role_link (
	id BIGSERIAL NOT NULL, 
	user_id BIGINT, 
	role_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES "user" (id), 
	FOREIGN KEY(role_id) REFERENCES role (id)
)
