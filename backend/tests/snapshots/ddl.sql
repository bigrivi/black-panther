CREATE TABLE department (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	sort INTEGER, 
	leader VARCHAR(255), 
	parent_id BIGINT, 
	path VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(parent_id) REFERENCES department (id)
)

CREATE TABLE enum (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	`key` VARCHAR(255) NOT NULL, 
	description VARCHAR(255), 
	PRIMARY KEY (id)
)

CREATE TABLE parameter (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	`key` VARCHAR(255) NOT NULL, 
	value VARCHAR(255) NOT NULL, 
	description VARCHAR(255), 
	is_system BOOL DEFAULT 1, 
	PRIMARY KEY (id)
)

CREATE TABLE position (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	code VARCHAR(255) NOT NULL, 
	description VARCHAR(255), 
	PRIMARY KEY (id)
)

CREATE TABLE resource (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	`key` VARCHAR(255) NOT NULL, 
	description VARCHAR(255), 
	PRIMARY KEY (id)
)

CREATE TABLE `role` (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	code VARCHAR(255), 
	description VARCHAR(255), 
	PRIMARY KEY (id)
)

CREATE TABLE sys_audit_log (
	trace_id VARCHAR(255), 
	entity VARCHAR(255) NOT NULL, 
	entity_id BIGINT, 
	action VARCHAR(255) NOT NULL, 
	actor_id BIGINT, 
	actor_name VARCHAR(255), 
	actor_type VARCHAR(255) NOT NULL, 
	token_name VARCHAR(255), 
	changes JSON COMMENT '[{field, old, new}]; sensitive values are masked', 
	id BIGINT NOT NULL AUTO_INCREMENT, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	PRIMARY KEY (id)
)

CREATE TABLE sys_job (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	job_id VARCHAR(255) NOT NULL, 
	trigger_type VARCHAR(255) NOT NULL, 
	trigger_args VARCHAR(255) NOT NULL, 
	enabled BOOL NOT NULL DEFAULT 1, 
	last_run_at DATETIME, 
	last_status VARCHAR(255), 
	PRIMARY KEY (id)
)

CREATE TABLE sys_job_log (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	job_id VARCHAR(255) NOT NULL, 
	started_at DATETIME NOT NULL, 
	ended_at DATETIME, 
	status VARCHAR(255) NOT NULL, 
	error VARCHAR(255), 
	trace_id VARCHAR(255), 
	PRIMARY KEY (id)
)

CREATE TABLE webhook (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	url VARCHAR(255) NOT NULL, 
	secret VARCHAR(255) NOT NULL, 
	events JSON, 
	PRIMARY KEY (id)
)

CREATE TABLE action (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	resource_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(resource_id) REFERENCES resource (id)
)

CREATE TABLE enum_item (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	value VARCHAR(255) NOT NULL, 
	sort INTEGER NOT NULL, 
	description VARCHAR(255), 
	enum_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(enum_id) REFERENCES enum (id)
)

CREATE TABLE toy (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	text1 VARCHAR(255) NOT NULL, 
	text2 VARCHAR(255) NOT NULL, 
	textarea1 VARCHAR(255), 
	switch1 BOOL, 
	checkbox1 BOOL, 
	select1 TINYINT, 
	department_id BIGINT, 
	position_id BIGINT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(department_id) REFERENCES department (id), 
	FOREIGN KEY(position_id) REFERENCES position (id)
)

CREATE TABLE webhook_delivery (
	webhook_id BIGINT NOT NULL, 
	event VARCHAR(255) NOT NULL, 
	status_code INTEGER, 
	attempt INTEGER NOT NULL, 
	error VARCHAR(255), 
	created_at DATETIME NOT NULL, 
	id BIGINT NOT NULL AUTO_INCREMENT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(webhook_id) REFERENCES webhook (id)
)

CREATE TABLE role_action_link (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	role_id BIGINT, 
	action_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(role_id) REFERENCES `role` (id), 
	FOREIGN KEY(action_id) REFERENCES action (id)
)

CREATE TABLE toy_detail (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	text1 VARCHAR(255) NOT NULL, 
	text2 VARCHAR(255) NOT NULL, 
	switch1 BOOL, 
	checkbox1 BOOL, 
	select1 TINYINT, 
	toy_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(toy_id) REFERENCES toy (id)
)

CREATE TABLE toy_role_link (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	toy_id BIGINT, 
	role_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(toy_id) REFERENCES toy (id), 
	FOREIGN KEY(role_id) REFERENCES `role` (id)
)

CREATE TABLE user (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	is_active BOOL, 
	is_superuser BOOL, 
	login_name VARCHAR(255) NOT NULL, 
	user_name VARCHAR(255) NOT NULL, 
	email VARCHAR(255), 
	phone VARCHAR(255), 
	avatar_id BIGINT, 
	department_id BIGINT, 
	gender_id BIGINT, 
	password VARCHAR(255) NOT NULL, 
	last_ip VARCHAR(255), 
	last_login_date DATETIME, 
	num_error_login INTEGER, 
	last_error_login DATETIME, 
	last_pwd_modify_date DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(department_id) REFERENCES department (id), 
	FOREIGN KEY(gender_id) REFERENCES enum_item (id)
)

CREATE TABLE api_token (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	user_id BIGINT NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	prefix VARCHAR(255) NOT NULL, 
	token_hash VARCHAR(255) NOT NULL, 
	expires_at DATETIME, 
	last_used_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES user (id)
)

CREATE TABLE attachment_file (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	name VARCHAR(255) NOT NULL, 
	size INTEGER, 
	extension VARCHAR(255), 
	mime_type VARCHAR(255), 
	path VARCHAR(255), 
	author_id BIGINT, 
	is_used BOOL DEFAULT 0, 
	PRIMARY KEY (id), 
	FOREIGN KEY(author_id) REFERENCES user (id)
)

CREATE TABLE sys_login_log (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	trace_id VARCHAR(255) NOT NULL, 
	user_name VARCHAR(255), 
	user_id BIGINT, 
	ip VARCHAR(255) NOT NULL, 
	user_agent VARCHAR(255) NOT NULL, 
	os VARCHAR(255), 
	browser VARCHAR(255), 
	device VARCHAR(255), 
	msg VARCHAR(255), 
	login_time DATETIME NOT NULL, 
	status INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES user (id)
)

CREATE TABLE sys_operation_log (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	valid_state BOOL DEFAULT 1, 
	created_at DATETIME NOT NULL DEFAULT now(), 
	updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, 
	expiry_at DATETIME, 
	trace_id VARCHAR(255) NOT NULL, 
	user_name VARCHAR(255), 
	user_id BIGINT, 
	actor_type VARCHAR(255) NOT NULL, 
	token_name VARCHAR(255), 
	method VARCHAR(255) NOT NULL, 
	title VARCHAR(255), 
	path VARCHAR(255) NOT NULL, 
	ip VARCHAR(255) NOT NULL, 
	user_agent VARCHAR(255) NOT NULL, 
	os VARCHAR(255), 
	browser VARCHAR(255), 
	device VARCHAR(255), 
	operation_desc VARCHAR(255) COMMENT 'Business description, e.g. ''create user''; distinct from title (endpoint description)', 
	operation_type TINYINT, 
	target VARCHAR(255) COMMENT 'Business object identifier; see args for the full payload', 
	args JSON, 
	code VARCHAR(255) NOT NULL, 
	msg VARCHAR(255), 
	cost_time FLOAT NOT NULL, 
	operation_time DATETIME NOT NULL, 
	status INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES user (id)
)

CREATE TABLE user_position_link (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT, 
	position_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES user (id), 
	FOREIGN KEY(position_id) REFERENCES position (id)
)

CREATE TABLE user_role_link (
	id BIGINT NOT NULL AUTO_INCREMENT, 
	user_id BIGINT, 
	role_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES user (id), 
	FOREIGN KEY(role_id) REFERENCES `role` (id)
)
