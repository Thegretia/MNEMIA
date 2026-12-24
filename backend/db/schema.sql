-- Generated from SQLAlchemy metadata by python -m backend.db.export_schema.

-- Schema only: it contains no application data or credentials.

CREATE EXTENSION IF NOT EXISTS vector;



CREATE TABLE programs (
	code VARCHAR(40) NOT NULL,
	name VARCHAR(160) NOT NULL,
	is_active BOOLEAN NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_programs PRIMARY KEY (id),
	CONSTRAINT uq_programs_code UNIQUE (code),
	CONSTRAINT uq_programs_name UNIQUE (name)
);

CREATE TABLE people (
	full_name VARCHAR(180) NOT NULL,
	normalized_name VARCHAR(180) NOT NULL,
	affiliation VARCHAR(180),
	email VARCHAR(320),
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_people PRIMARY KEY (id)
);

CREATE INDEX ix_people_normalized_name ON people (normalized_name);

CREATE TABLE users (
	full_name VARCHAR(180) NOT NULL,
	email VARCHAR(320) NOT NULL,
	password_hash TEXT NOT NULL,
	matricule VARCHAR(80),
	grade VARCHAR(120),
	account_status VARCHAR(8) NOT NULL,
	email_verified_at TIMESTAMP WITH TIME ZONE,
	failed_login_attempts INTEGER NOT NULL,
	locked_until TIMESTAMP WITH TIME ZONE,
	last_login_at TIMESTAMP WITH TIME ZONE,
	token_version INTEGER NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_users PRIMARY KEY (id),
	CONSTRAINT uq_users_matricule UNIQUE (matricule),
	CONSTRAINT ck_users_account_status CHECK (account_status IN ('pending', 'active', 'disabled'))
);

CREATE INDEX ix_users_email ON users (email);

CREATE UNIQUE INDEX uq_users_email_ci ON users (lower(email));

CREATE INDEX ix_users_account_status ON users (account_status);

CREATE TABLE roles (
	code VARCHAR(50) NOT NULL,
	name VARCHAR(120) NOT NULL,
	description TEXT,
	parent_role_id UUID,
	is_system_role BOOLEAN NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_roles PRIMARY KEY (id),
	CONSTRAINT uq_roles_code UNIQUE (code),
	CONSTRAINT fk_roles_parent_role_id_roles FOREIGN KEY(parent_role_id) REFERENCES roles (id) ON DELETE RESTRICT
);

CREATE TABLE academic_years (
	year INTEGER NOT NULL,
	label VARCHAR(40) NOT NULL,
	is_active BOOLEAN NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_academic_years PRIMARY KEY (id),
	CONSTRAINT ck_academic_years_academic_year_range CHECK (year >= 1950 AND year <= 2100),
	CONSTRAINT uq_academic_years_year UNIQUE (year),
	CONSTRAINT uq_academic_years_label UNIQUE (label)
);

CREATE TABLE memories (
	theme TEXT,
	abstract TEXT,
	year INTEGER,
	program_id UUID,
	publication_status VARCHAR(12) NOT NULL,
	access_level VARCHAR(12) NOT NULL,
	embargo_until DATE,
	review_status VARCHAR(16) NOT NULL,
	reviewed_by_id UUID,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_memories PRIMARY KEY (id),
	CONSTRAINT ck_memories_published_requires_review CHECK (publication_status != 'published' OR review_status = 'approved'),
	CONSTRAINT ck_memories_published_requires_theme CHECK (publication_status != 'published' OR theme IS NOT NULL),
	CONSTRAINT ck_memories_embargo_requires_date CHECK (access_level != 'embargoed' OR embargo_until IS NOT NULL),
	CONSTRAINT fk_memories_program_id_programs FOREIGN KEY(program_id) REFERENCES programs (id) ON DELETE SET NULL,
	CONSTRAINT ck_memories_publication_status CHECK (publication_status IN ('needs_review', 'published', 'unpublished', 'archived')),
	CONSTRAINT ck_memories_access_level CHECK (access_level IN ('normal', 'confidential', 'embargoed')),
	CONSTRAINT ck_memories_review_status CHECK (review_status IN ('not_reviewed', 'approved', 'needs_correction', 'rejected')),
	CONSTRAINT fk_memories_reviewed_by_id_users FOREIGN KEY(reviewed_by_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_memories_publication_access ON memories (publication_status, access_level);

CREATE INDEX ix_memories_year_program ON memories (year, program_id);

CREATE TABLE user_roles (
	user_id UUID NOT NULL,
	role_id UUID NOT NULL,
	granted_by_id UUID,
	granted_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	is_active BOOLEAN NOT NULL,
	CONSTRAINT pk_user_roles PRIMARY KEY (user_id, role_id),
	CONSTRAINT fk_user_roles_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
	CONSTRAINT fk_user_roles_role_id_roles FOREIGN KEY(role_id) REFERENCES roles (id) ON DELETE RESTRICT,
	CONSTRAINT fk_user_roles_granted_by_id_users FOREIGN KEY(granted_by_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_user_roles_role_active ON user_roles (role_id, is_active);

CREATE TABLE audit_logs (
	actor_id UUID,
	action VARCHAR(100) NOT NULL,
	target_type VARCHAR(100),
	target_id VARCHAR(100),
	outcome VARCHAR(40) NOT NULL,
	details JSON NOT NULL,
	request_id VARCHAR(100),
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_audit_logs PRIMARY KEY (id),
	CONSTRAINT fk_audit_logs_actor_id_users FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_audit_logs_created_action ON audit_logs (created_at, action);

CREATE TABLE notifications (
	user_id UUID NOT NULL,
	kind VARCHAR(80) NOT NULL,
	message TEXT NOT NULL,
	payload JSON NOT NULL,
	read_at TIMESTAMP WITH TIME ZONE,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_notifications PRIMARY KEY (id),
	CONSTRAINT fk_notifications_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notifications_user_read ON notifications (user_id, read_at);

CREATE TABLE import_batches (
	created_by_id UUID NOT NULL,
	status VARCHAR(21) NOT NULL,
	idempotency_key VARCHAR(160),
	total_files INTEGER NOT NULL,
	processed_files INTEGER NOT NULL,
	succeeded_files INTEGER NOT NULL,
	failed_files INTEGER NOT NULL,
	started_at TIMESTAMP WITH TIME ZONE,
	finished_at TIMESTAMP WITH TIME ZONE,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_import_batches PRIMARY KEY (id),
	CONSTRAINT ck_import_batches_total_files_nonnegative CHECK (total_files >= 0),
	CONSTRAINT ck_import_batches_processed_files_range CHECK (processed_files >= 0 AND processed_files <= total_files),
	CONSTRAINT ck_import_batches_batch_result_counts_nonnegative CHECK (succeeded_files >= 0 AND failed_files >= 0),
	CONSTRAINT fk_import_batches_created_by_id_users FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE RESTRICT,
	CONSTRAINT ck_import_batches_batch_status CHECK (status IN ('queued', 'running', 'completed', 'completed_with_errors', 'failed', 'cancelled')),
	CONSTRAINT uq_import_batches_idempotency_key UNIQUE (idempotency_key)
);

CREATE INDEX ix_import_batches_creator_status ON import_batches (created_by_id, status);

CREATE TABLE teachers (
	person_id UUID NOT NULL,
	user_id UUID,
	grade VARCHAR(120),
	is_active BOOLEAN NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_teachers PRIMARY KEY (id),
	CONSTRAINT uq_teachers_person_id UNIQUE (person_id),
	CONSTRAINT fk_teachers_person_id_people FOREIGN KEY(person_id) REFERENCES people (id) ON DELETE RESTRICT,
	CONSTRAINT uq_teachers_user_id UNIQUE (user_id),
	CONSTRAINT fk_teachers_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_teachers_is_active ON teachers (is_active);

CREATE TABLE chat_sessions (
	user_id UUID NOT NULL,
	memory_id UUID NOT NULL,
	title VARCHAR(200),
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_chat_sessions PRIMARY KEY (id),
	CONSTRAINT fk_chat_sessions_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
	CONSTRAINT fk_chat_sessions_memory_id_memories FOREIGN KEY(memory_id) REFERENCES memories (id) ON DELETE CASCADE
);

CREATE INDEX ix_chat_sessions_user_memory ON chat_sessions (user_id, memory_id);

CREATE TABLE memory_participants (
	memory_id UUID NOT NULL,
	person_id UUID NOT NULL,
	participant_type VARCHAR(10) NOT NULL,
	position INTEGER NOT NULL,
	source_text TEXT,
	CONSTRAINT pk_memory_participants PRIMARY KEY (memory_id, person_id, participant_type),
	CONSTRAINT uq_memory_participant_order UNIQUE (memory_id, participant_type, position),
	CONSTRAINT fk_memory_participants_memory_id_memories FOREIGN KEY(memory_id) REFERENCES memories (id) ON DELETE CASCADE,
	CONSTRAINT fk_memory_participants_person_id_people FOREIGN KEY(person_id) REFERENCES people (id) ON DELETE RESTRICT,
	CONSTRAINT ck_memory_participants_participant_type CHECK (participant_type IN ('author', 'supervisor'))
);

CREATE INDEX ix_memory_participants_person ON memory_participants (person_id);

CREATE TABLE document_sources (
	memory_id UUID,
	uploaded_by_id UUID NOT NULL,
	original_filename VARCHAR(255) NOT NULL,
	media_type VARCHAR(120) NOT NULL,
	source_filename VARCHAR(255),
	source_media_type VARCHAR(120),
	source_size_bytes BIGINT,
	source_sha256 VARCHAR(64),
	kind VARCHAR(11) NOT NULL,
	status VARCHAR(8) NOT NULL,
	size_bytes BIGINT NOT NULL,
	sha256 VARCHAR(64) NOT NULL,
	storage_key VARCHAR(512) NOT NULL,
	is_temporary BOOLEAN NOT NULL,
	expires_at TIMESTAMP WITH TIME ZONE,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_document_sources PRIMARY KEY (id),
	CONSTRAINT ck_document_sources_file_size_limit CHECK (size_bytes >= 0 AND size_bytes <= 52428800),
	CONSTRAINT ck_document_sources_source_file_size_limit CHECK (source_size_bytes IS NULL OR (source_size_bytes >= 0 AND source_size_bytes <= 52428800)),
	CONSTRAINT fk_document_sources_memory_id_memories FOREIGN KEY(memory_id) REFERENCES memories (id) ON DELETE SET NULL,
	CONSTRAINT fk_document_sources_uploaded_by_id_users FOREIGN KEY(uploaded_by_id) REFERENCES users (id) ON DELETE RESTRICT,
	CONSTRAINT ck_document_sources_document_kind CHECK (kind IN ('memory_pdf', 'cover_image', 'search_page')),
	CONSTRAINT ck_document_sources_document_status CHECK (status IN ('received', 'ready', 'rejected', 'archived')),
	CONSTRAINT uq_document_sources_storage_key UNIQUE (storage_key)
);

CREATE INDEX ix_document_sources_memory ON document_sources (memory_id);

CREATE INDEX ix_document_sources_sha256 ON document_sources (sha256);

CREATE TABLE chat_messages (
	session_id UUID NOT NULL,
	role VARCHAR(9) NOT NULL,
	content TEXT NOT NULL,
	source_pages JSON NOT NULL,
	rating INTEGER,
	retrieval_metadata JSON NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_chat_messages PRIMARY KEY (id),
	CONSTRAINT ck_chat_messages_rating_range CHECK (rating IS NULL OR (rating >= 1 AND rating <= 5)),
	CONSTRAINT fk_chat_messages_session_id_chat_sessions FOREIGN KEY(session_id) REFERENCES chat_sessions (id) ON DELETE CASCADE,
	CONSTRAINT ck_chat_messages_chat_message_role CHECK (role IN ('user', 'assistant'))
);

CREATE INDEX ix_chat_messages_session_created ON chat_messages (session_id, created_at);

CREATE TABLE indexed_passages (
	memory_id UUID NOT NULL,
	document_id UUID,
	page_number INTEGER NOT NULL,
	chunk_number INTEGER NOT NULL,
	content TEXT NOT NULL,
	content_hash VARCHAR(64) NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_indexed_passages PRIMARY KEY (id),
	CONSTRAINT uq_passage_source_position UNIQUE (memory_id, document_id, page_number, chunk_number),
	CONSTRAINT fk_indexed_passages_memory_id_memories FOREIGN KEY(memory_id) REFERENCES memories (id) ON DELETE CASCADE,
	CONSTRAINT fk_indexed_passages_document_id_document_sources FOREIGN KEY(document_id) REFERENCES document_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_indexed_passages_content_hash ON indexed_passages (content_hash);

CREATE INDEX ix_indexed_passages_memory_page ON indexed_passages (memory_id, page_number);

CREATE TABLE axis1_document_identifiers (
	id SERIAL NOT NULL,
	document_id UUID NOT NULL,
	CONSTRAINT pk_axis1_document_identifiers PRIMARY KEY (id),
	CONSTRAINT ck_axis1_document_identifiers_axis1_identifier_range CHECK (id >= 1 AND id <= 99999),
	CONSTRAINT uq_axis1_document_identifiers_document_id UNIQUE (document_id),
	CONSTRAINT fk_axis1_document_identifiers_document_id_document_sources FOREIGN KEY(document_id) REFERENCES document_sources (id) ON DELETE CASCADE
);

CREATE TABLE processing_jobs (
	batch_id UUID,
	document_id UUID NOT NULL,
	requested_by_id UUID NOT NULL,
	job_type VARCHAR(13) NOT NULL,
	status VARCHAR(14) NOT NULL,
	progress INTEGER NOT NULL,
	idempotency_key VARCHAR(160),
	model_versions JSON NOT NULL,
	error_code VARCHAR(80),
	error_message TEXT,
	started_at TIMESTAMP WITH TIME ZONE,
	finished_at TIMESTAMP WITH TIME ZONE,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_processing_jobs PRIMARY KEY (id),
	CONSTRAINT ck_processing_jobs_progress_range CHECK (progress >= 0 AND progress <= 100),
	CONSTRAINT uq_processing_jobs_idempotency_key UNIQUE (idempotency_key),
	CONSTRAINT fk_processing_jobs_batch_id_import_batches FOREIGN KEY(batch_id) REFERENCES import_batches (id) ON DELETE SET NULL,
	CONSTRAINT fk_processing_jobs_document_id_document_sources FOREIGN KEY(document_id) REFERENCES document_sources (id) ON DELETE CASCADE,
	CONSTRAINT fk_processing_jobs_requested_by_id_users FOREIGN KEY(requested_by_id) REFERENCES users (id) ON DELETE RESTRICT,
	CONSTRAINT ck_processing_jobs_job_type CHECK (job_type IN ('memory_import', 'page_search')),
	CONSTRAINT ck_processing_jobs_job_status CHECK (status IN ('queued', 'running', 'succeeded', 'not_recognized', 'failed', 'cancelled'))
);

CREATE INDEX ix_processing_jobs_document_status ON processing_jobs (document_id, status);

CREATE INDEX ix_processing_jobs_batch_status ON processing_jobs (batch_id, status);

CREATE TABLE passage_embeddings (
	passage_id UUID NOT NULL,
	model_name VARCHAR(160) NOT NULL,
	dimensions INTEGER NOT NULL,
	vector VECTOR,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_passage_embeddings PRIMARY KEY (id),
	CONSTRAINT uq_passage_embedding_model UNIQUE (passage_id, model_name),
	CONSTRAINT ck_passage_embeddings_embedding_dimensions_positive CHECK (dimensions > 0),
	CONSTRAINT fk_passage_embeddings_passage_id_indexed_passages FOREIGN KEY(passage_id) REFERENCES indexed_passages (id) ON DELETE CASCADE
);

CREATE INDEX ix_passage_embeddings_model_dimension ON passage_embeddings (model_name, dimensions);

CREATE TABLE extraction_results (
	job_id UUID NOT NULL,
	document_id UUID NOT NULL,
	classification_scores JSON NOT NULL,
	zones JSON NOT NULL,
	fields_raw JSON NOT NULL,
	fields_normalized JSON NOT NULL,
	id UUID NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	CONSTRAINT pk_extraction_results PRIMARY KEY (id),
	CONSTRAINT uq_extraction_results_job_id UNIQUE (job_id),
	CONSTRAINT fk_extraction_results_job_id_processing_jobs FOREIGN KEY(job_id) REFERENCES processing_jobs (id) ON DELETE CASCADE,
	CONSTRAINT fk_extraction_results_document_id_document_sources FOREIGN KEY(document_id) REFERENCES document_sources (id) ON DELETE CASCADE
);
