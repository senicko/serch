--
-- PostgreSQL database dump
--


-- Dumped from database version 18.7 (Debian 18.7-1.pgdg13+5)
-- Dumped by pg_dump version 18.7 (Debian 18.7-1.pgdg13+5)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: langgraph; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA langgraph;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: checkpoint_blobs; Type: TABLE; Schema: langgraph; Owner: -
--

CREATE TABLE langgraph.checkpoint_blobs (
    thread_id text NOT NULL,
    checkpoint_ns text DEFAULT ''::text NOT NULL,
    channel text NOT NULL,
    version text NOT NULL,
    type text NOT NULL,
    blob bytea
);


--
-- Name: checkpoint_migrations; Type: TABLE; Schema: langgraph; Owner: -
--

CREATE TABLE langgraph.checkpoint_migrations (
    v integer NOT NULL
);


--
-- Name: checkpoint_writes; Type: TABLE; Schema: langgraph; Owner: -
--

CREATE TABLE langgraph.checkpoint_writes (
    thread_id text NOT NULL,
    checkpoint_ns text DEFAULT ''::text NOT NULL,
    checkpoint_id text NOT NULL,
    task_id text NOT NULL,
    idx integer NOT NULL,
    channel text NOT NULL,
    type text,
    blob bytea NOT NULL,
    task_path text DEFAULT ''::text NOT NULL
);


--
-- Name: checkpoints; Type: TABLE; Schema: langgraph; Owner: -
--

CREATE TABLE langgraph.checkpoints (
    thread_id text NOT NULL,
    checkpoint_ns text DEFAULT ''::text NOT NULL,
    checkpoint_id text NOT NULL,
    parent_checkpoint_id text,
    type text,
    checkpoint jsonb NOT NULL,
    metadata jsonb DEFAULT '{}'::jsonb NOT NULL
);


--
-- Name: chats; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.chats (
    id uuid DEFAULT uuidv7() NOT NULL,
    project_id uuid NOT NULL,
    title text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    is_title_pending boolean DEFAULT false NOT NULL,
    CONSTRAINT chats_title_check CHECK ((btrim(title) <> ''::text))
);


--
-- Name: document_deletions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.document_deletions (
    document_id uuid NOT NULL,
    delete_after timestamp with time zone NOT NULL
);


--
-- Name: documents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.documents (
    id uuid DEFAULT uuidv7() NOT NULL,
    project_id uuid NOT NULL,
    file_name text NOT NULL,
    size_bytes bigint NOT NULL,
    sha256 bytea NOT NULL,
    status text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    attempt integer DEFAULT 0 NOT NULL,
    lease_expires_at timestamp with time zone,
    enqueued_at timestamp with time zone DEFAULT now() NOT NULL,
    error_code text,
    CONSTRAINT documents_error_code_check CHECK (((status = 'failed'::text) = (error_code IS NOT NULL))),
    CONSTRAINT documents_file_name_check CHECK ((btrim(file_name) <> ''::text)),
    CONSTRAINT documents_lease_check CHECK (((status = 'processing'::text) = (lease_expires_at IS NOT NULL))),
    CONSTRAINT documents_sha256_check CHECK ((octet_length(sha256) = 32)),
    CONSTRAINT documents_size_bytes_check CHECK ((size_bytes > 0)),
    CONSTRAINT documents_status_check CHECK ((status = ANY (ARRAY['uploading'::text, 'queued'::text, 'processing'::text, 'searchable'::text, 'complete'::text, 'failed'::text])))
);


--
-- Name: login_codes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.login_codes (
    id uuid DEFAULT uuidv7() NOT NULL,
    email text NOT NULL,
    code_hash bytea NOT NULL,
    attempts integer DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used_at timestamp with time zone
);


--
-- Name: messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.messages (
    id uuid DEFAULT uuidv7() NOT NULL,
    chat_id uuid NOT NULL,
    run_id uuid NOT NULL,
    role text NOT NULL,
    content text NOT NULL,
    citations jsonb DEFAULT '[]'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT messages_citations_check CHECK ((jsonb_typeof(citations) = 'array'::text)),
    CONSTRAINT messages_content_check CHECK ((btrim(content) <> ''::text)),
    CONSTRAINT messages_role_check CHECK ((role = ANY (ARRAY['user'::text, 'assistant'::text])))
);


--
-- Name: outbox_messages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.outbox_messages (
    id uuid DEFAULT uuidv7() NOT NULL,
    job_name text NOT NULL,
    payload jsonb NOT NULL,
    claimed_until timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: projects; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.projects (
    id uuid DEFAULT uuidv7() NOT NULL,
    user_id uuid NOT NULL,
    name text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT projects_name_check CHECK ((btrim(name) <> ''::text))
);


--
-- Name: runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.runs (
    id uuid NOT NULL,
    chat_id uuid NOT NULL,
    graph_thread_id uuid NOT NULL,
    workflow text NOT NULL,
    workflow_version integer NOT NULL,
    status text DEFAULT 'queued'::text NOT NULL,
    attempt integer DEFAULT 0 NOT NULL,
    lease_expires_at timestamp with time zone,
    cancel_requested_at timestamp with time zone,
    enqueued_at timestamp with time zone DEFAULT now() NOT NULL,
    error_code text,
    events jsonb,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    ended_at timestamp with time zone,
    CONSTRAINT runs_ended_at_check CHECK (((status = ANY (ARRAY['queued'::text, 'running'::text])) = (ended_at IS NULL))),
    CONSTRAINT runs_error_code_check CHECK (((status = 'failed'::text) = (error_code IS NOT NULL))),
    CONSTRAINT runs_events_check CHECK ((jsonb_typeof(events) = 'array'::text)),
    CONSTRAINT runs_lease_check CHECK (((status = 'running'::text) = (lease_expires_at IS NOT NULL))),
    CONSTRAINT runs_status_check CHECK ((status = ANY (ARRAY['queued'::text, 'running'::text, 'completed'::text, 'interrupted'::text, 'cancelled'::text, 'failed'::text])))
);


--
-- Name: schema_migrations; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.schema_migrations (
    version character varying NOT NULL
);


--
-- Name: sessions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.sessions (
    token_hash bytea NOT NULL,
    user_id uuid NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    expires_at timestamp with time zone NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id uuid DEFAULT uuidv7() NOT NULL,
    email text NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT users_email_check CHECK (((email = btrim(email)) AND (email <> ''::text)))
);


--
-- Name: checkpoint_blobs checkpoint_blobs_pkey; Type: CONSTRAINT; Schema: langgraph; Owner: -
--

ALTER TABLE ONLY langgraph.checkpoint_blobs
    ADD CONSTRAINT checkpoint_blobs_pkey PRIMARY KEY (thread_id, checkpoint_ns, channel, version);


--
-- Name: checkpoint_migrations checkpoint_migrations_pkey; Type: CONSTRAINT; Schema: langgraph; Owner: -
--

ALTER TABLE ONLY langgraph.checkpoint_migrations
    ADD CONSTRAINT checkpoint_migrations_pkey PRIMARY KEY (v);


--
-- Name: checkpoint_writes checkpoint_writes_pkey; Type: CONSTRAINT; Schema: langgraph; Owner: -
--

ALTER TABLE ONLY langgraph.checkpoint_writes
    ADD CONSTRAINT checkpoint_writes_pkey PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id, task_id, idx);


--
-- Name: checkpoints checkpoints_pkey; Type: CONSTRAINT; Schema: langgraph; Owner: -
--

ALTER TABLE ONLY langgraph.checkpoints
    ADD CONSTRAINT checkpoints_pkey PRIMARY KEY (thread_id, checkpoint_ns, checkpoint_id);


--
-- Name: chats chats_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chats
    ADD CONSTRAINT chats_pkey PRIMARY KEY (id);


--
-- Name: document_deletions document_deletions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.document_deletions
    ADD CONSTRAINT document_deletions_pkey PRIMARY KEY (document_id);


--
-- Name: documents documents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_pkey PRIMARY KEY (id);


--
-- Name: login_codes login_codes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.login_codes
    ADD CONSTRAINT login_codes_pkey PRIMARY KEY (id);


--
-- Name: messages messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_pkey PRIMARY KEY (id);


--
-- Name: outbox_messages outbox_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.outbox_messages
    ADD CONSTRAINT outbox_messages_pkey PRIMARY KEY (id);


--
-- Name: projects projects_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_pkey PRIMARY KEY (id);


--
-- Name: runs runs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.runs
    ADD CONSTRAINT runs_pkey PRIMARY KEY (id);


--
-- Name: schema_migrations schema_migrations_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.schema_migrations
    ADD CONSTRAINT schema_migrations_pkey PRIMARY KEY (version);


--
-- Name: sessions sessions_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_pkey PRIMARY KEY (token_hash);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: checkpoint_blobs_thread_id_idx; Type: INDEX; Schema: langgraph; Owner: -
--

CREATE INDEX checkpoint_blobs_thread_id_idx ON langgraph.checkpoint_blobs USING btree (thread_id);


--
-- Name: checkpoint_writes_thread_id_idx; Type: INDEX; Schema: langgraph; Owner: -
--

CREATE INDEX checkpoint_writes_thread_id_idx ON langgraph.checkpoint_writes USING btree (thread_id);


--
-- Name: checkpoints_thread_id_idx; Type: INDEX; Schema: langgraph; Owner: -
--

CREATE INDEX checkpoints_thread_id_idx ON langgraph.checkpoints USING btree (thread_id);


--
-- Name: chats_project_id_created_at_id_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX chats_project_id_created_at_id_idx ON public.chats USING btree (project_id, created_at DESC, id DESC);


--
-- Name: document_deletions_delete_after_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX document_deletions_delete_after_idx ON public.document_deletions USING btree (delete_after);


--
-- Name: documents_enqueued_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX documents_enqueued_at_idx ON public.documents USING btree (enqueued_at) WHERE (status = 'queued'::text);


--
-- Name: documents_lease_expires_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX documents_lease_expires_at_idx ON public.documents USING btree (lease_expires_at) WHERE (status = 'processing'::text);


--
-- Name: documents_project_id_created_at_id_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX documents_project_id_created_at_id_idx ON public.documents USING btree (project_id, created_at DESC, id DESC);


--
-- Name: documents_project_id_sha256_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX documents_project_id_sha256_key ON public.documents USING btree (project_id, sha256);


--
-- Name: documents_uploading_created_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX documents_uploading_created_at_idx ON public.documents USING btree (created_at) WHERE (status = 'uploading'::text);


--
-- Name: login_codes_email_created_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX login_codes_email_created_at_idx ON public.login_codes USING btree (email, created_at);


--
-- Name: messages_chat_id_created_at_id_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX messages_chat_id_created_at_id_idx ON public.messages USING btree (chat_id, created_at, id);


--
-- Name: messages_run_id_role_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX messages_run_id_role_key ON public.messages USING btree (run_id, role);


--
-- Name: outbox_messages_created_at_id_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX outbox_messages_created_at_id_idx ON public.outbox_messages USING btree (created_at, id);


--
-- Name: projects_user_id_created_at_id_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX projects_user_id_created_at_id_idx ON public.projects USING btree (user_id, created_at DESC, id DESC);


--
-- Name: runs_active_chat_id_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX runs_active_chat_id_key ON public.runs USING btree (chat_id) WHERE (status = ANY (ARRAY['queued'::text, 'running'::text]));


--
-- Name: runs_chat_id_created_at_id_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX runs_chat_id_created_at_id_idx ON public.runs USING btree (chat_id, created_at DESC, id DESC);


--
-- Name: runs_enqueued_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX runs_enqueued_at_idx ON public.runs USING btree (enqueued_at) WHERE (status = 'queued'::text);


--
-- Name: runs_graph_thread_id_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX runs_graph_thread_id_idx ON public.runs USING btree (graph_thread_id);


--
-- Name: runs_lease_expires_at_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX runs_lease_expires_at_idx ON public.runs USING btree (lease_expires_at) WHERE (status = 'running'::text);


--
-- Name: sessions_user_id_idx; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX sessions_user_id_idx ON public.sessions USING btree (user_id);


--
-- Name: users_email_key; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX users_email_key ON public.users USING btree (lower(email));


--
-- Name: chats chats_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chats
    ADD CONSTRAINT chats_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id) ON DELETE CASCADE;


--
-- Name: documents documents_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: messages messages_chat_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_chat_id_fkey FOREIGN KEY (chat_id) REFERENCES public.chats(id) ON DELETE CASCADE;


--
-- Name: messages messages_run_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.messages
    ADD CONSTRAINT messages_run_id_fkey FOREIGN KEY (run_id) REFERENCES public.runs(id) ON DELETE CASCADE;


--
-- Name: projects projects_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: runs runs_chat_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.runs
    ADD CONSTRAINT runs_chat_id_fkey FOREIGN KEY (chat_id) REFERENCES public.chats(id) ON DELETE CASCADE;


--
-- Name: runs runs_graph_thread_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.runs
    ADD CONSTRAINT runs_graph_thread_id_fkey FOREIGN KEY (graph_thread_id) REFERENCES public.runs(id);


--
-- Name: sessions sessions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.sessions
    ADD CONSTRAINT sessions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

