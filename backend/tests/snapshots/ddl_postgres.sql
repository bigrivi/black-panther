CREATE TABLE custom_field_def (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	label JSONB NOT NULL, 
	type VARCHAR NOT NULL, 
	required BOOLEAN DEFAULT false NOT NULL, 
	default_value JSONB, 
	options JSONB, 
	config JSONB, 
	show_in_list BOOLEAN DEFAULT true NOT NULL, 
	filterable BOOLEAN DEFAULT false NOT NULL, 
	sortable BOOLEAN DEFAULT false NOT NULL, 
	searchable BOOLEAN DEFAULT false NOT NULL, 
	sensitive BOOLEAN DEFAULT false NOT NULL, 
	read_roles JSONB NOT NULL, 
	write_roles JSONB NOT NULL, 
	sort_order INTEGER NOT NULL, 
	status VARCHAR NOT NULL, 
	entity VARCHAR NOT NULL, 
	key VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_custom_field_def_entity_key UNIQUE (entity, key)
)

CREATE TABLE custom_field_entity_state (
	entity VARCHAR NOT NULL, 
	version INTEGER NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (entity)
)

CREATE TABLE dashboard (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR(100) NOT NULL, 
	owner_id BIGINT, 
	is_default BOOLEAN NOT NULL, 
	layout JSONB, 
	PRIMARY KEY (id)
)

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

CREATE TABLE notification (
	user_id BIGINT NOT NULL, 
	type VARCHAR(100) NOT NULL, 
	level VARCHAR(20) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	body TEXT, 
	link VARCHAR(500), 
	entity VARCHAR(100), 
	entity_id BIGINT, 
	read_at TIMESTAMP WITHOUT TIME ZONE, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id)
)

CREATE TABLE notification_channel (
	type VARCHAR(20) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	config JSONB, 
	enabled BOOLEAN NOT NULL, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id)
)

CREATE TABLE notification_delivery (
	event_id BIGINT NOT NULL, 
	rule_id BIGINT NOT NULL, 
	user_id BIGINT NOT NULL, 
	channel VARCHAR(20) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	attempts INTEGER NOT NULL, 
	last_error TEXT, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_notification_delivery UNIQUE (event_id, rule_id, user_id, channel)
)

CREATE TABLE notification_preference (
	user_id BIGINT NOT NULL, 
	event_type VARCHAR(100) NOT NULL, 
	channel VARCHAR(20) NOT NULL, 
	enabled BOOLEAN NOT NULL, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_notification_preference UNIQUE (user_id, event_type, channel)
)

CREATE TABLE notification_rule (
	name VARCHAR(100) NOT NULL, 
	event_type VARCHAR(100) NOT NULL, 
	entity VARCHAR(100), 
	condition JSONB, 
	recipients JSONB, 
	template_key VARCHAR(100) NOT NULL, 
	channels JSONB, 
	mandatory BOOLEAN NOT NULL, 
	enabled BOOLEAN NOT NULL, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id)
)

CREATE TABLE notification_template (
	key VARCHAR(100) NOT NULL, 
	locale VARCHAR(10) NOT NULL, 
	channel VARCHAR(20) NOT NULL, 
	subject VARCHAR(200) NOT NULL, 
	body TEXT, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_notification_template_key UNIQUE (key, locale, channel)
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

CREATE TABLE record_comment (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	entity VARCHAR(100) NOT NULL, 
	entity_id BIGINT NOT NULL, 
	parent_id BIGINT, 
	author_id BIGINT NOT NULL, 
	body TEXT, 
	mentions JSONB, 
	edited_at TIMESTAMP WITHOUT TIME ZONE, 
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
	data_scope SMALLINT NOT NULL, 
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

CREATE TABLE sys_event_outbox (
	event_type VARCHAR(100) NOT NULL, 
	entity VARCHAR(100), 
	entity_id BIGINT, 
	payload JSONB, 
	actor_id BIGINT, 
	actor_type VARCHAR(20) NOT NULL, 
	trace_id VARCHAR(64), 
	status VARCHAR(20) NOT NULL, 
	attempts INTEGER NOT NULL, 
	next_attempt_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	locked_by VARCHAR(100), 
	locked_until TIMESTAMP WITHOUT TIME ZONE, 
	last_error VARCHAR(2000), 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	id BIGSERIAL NOT NULL, 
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

CREATE TABLE sys_menu (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	name VARCHAR NOT NULL, 
	label_key VARCHAR NOT NULL, 
	icon VARCHAR, 
	path VARCHAR, 
	sort INTEGER NOT NULL, 
	visible BOOLEAN NOT NULL, 
	resource_key VARCHAR, 
	parent_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(parent_id) REFERENCES sys_menu (id)
)

CREATE TABLE sys_task (
	type VARCHAR(100) NOT NULL, 
	params JSONB, 
	status VARCHAR(20) NOT NULL, 
	progress INTEGER NOT NULL, 
	message VARCHAR(255), 
	result JSONB, 
	error TEXT, 
	created_by BIGINT, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	started_at TIMESTAMP WITHOUT TIME ZONE, 
	finished_at TIMESTAMP WITHOUT TIME ZONE, 
	attempts INTEGER NOT NULL, 
	max_attempts INTEGER NOT NULL, 
	locked_by VARCHAR(100), 
	locked_until TIMESTAMP WITHOUT TIME ZONE, 
	cancel_requested BOOLEAN NOT NULL, 
	id BIGSERIAL NOT NULL, 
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

CREATE TABLE dashboard_widget (
	dashboard_id BIGINT NOT NULL, 
	type VARCHAR(20) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	config JSONB, 
	"order" INTEGER NOT NULL, 
	size VARCHAR(1) NOT NULL, 
	id BIGSERIAL NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_dashboard_widget_order UNIQUE (dashboard_id, "order"), 
	FOREIGN KEY(dashboard_id) REFERENCES dashboard (id)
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
	status BOOLEAN, 
	is_default BOOLEAN, 
	tag VARCHAR, 
	description VARCHAR, 
	enum_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(enum_id) REFERENCES enum (id)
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

CREATE TABLE sys_announcement (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	title VARCHAR NOT NULL, 
	body TEXT NOT NULL, 
	pinned BOOLEAN DEFAULT false, 
	scope_type VARCHAR NOT NULL, 
	scope_ids JSONB NOT NULL, 
	publisher_id BIGINT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(publisher_id) REFERENCES "user" (id)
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

CREATE TABLE toy (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	created_by BIGINT, 
	department_id BIGINT, 
	custom_data JSONB, 
	text1 VARCHAR NOT NULL, 
	text2 VARCHAR NOT NULL, 
	textarea1 VARCHAR, 
	switch1 BOOLEAN, 
	checkbox1 BOOLEAN, 
	select1 SMALLINT, 
	position_id BIGINT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(created_by) REFERENCES "user" (id), 
	FOREIGN KEY(department_id) REFERENCES department (id), 
	FOREIGN KEY(position_id) REFERENCES position (id)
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

CREATE TABLE record_comment_attachment (
	id BIGSERIAL NOT NULL, 
	comment_id BIGINT NOT NULL, 
	attachment_id BIGINT NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_record_comment_attachment UNIQUE (comment_id, attachment_id), 
	FOREIGN KEY(comment_id) REFERENCES record_comment (id), 
	FOREIGN KEY(attachment_id) REFERENCES attachment_file (id)
)

CREATE TABLE sys_announcement_read (
	id BIGSERIAL NOT NULL, 
	valid_state BOOLEAN DEFAULT true, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now(), 
	expiry_at TIMESTAMP WITHOUT TIME ZONE, 
	announcement_id BIGINT NOT NULL, 
	user_id BIGINT NOT NULL, 
	read_at TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_announcement_read UNIQUE (announcement_id, user_id), 
	FOREIGN KEY(announcement_id) REFERENCES sys_announcement (id), 
	FOREIGN KEY(user_id) REFERENCES "user" (id)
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
