CREATE TABLE IF NOT EXISTS persona (
  persona_id    text PRIMARY KEY,
  spec_version  int  NOT NULL DEFAULT 1,
  definition    jsonb NOT NULL,
  tags          text[] NOT NULL DEFAULT '{}',
  seed          jsonb,
  created       timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now(),
  name  text GENERATED ALWAYS AS (definition->'identity'->>'name') STORED,
  role  text GENERATED ALWAYS AS (definition->'identity'->>'role') STORED,
  era   text GENERATED ALWAYS AS (definition->'identity'->>'era')  STORED
);
-- CREATE TABLE IF NOT EXISTS skips existing tables, so add seed idempotently.
ALTER TABLE persona ADD COLUMN IF NOT EXISTS seed jsonb;
CREATE INDEX IF NOT EXISTS persona_definition_gin ON persona USING gin (definition);
CREATE INDEX IF NOT EXISTS persona_tags_gin ON persona USING gin (tags);
CREATE INDEX IF NOT EXISTS persona_role_idx ON persona (role);
CREATE INDEX IF NOT EXISTS persona_era_idx ON persona (era);

CREATE TABLE IF NOT EXISTS persona_runtime (
  persona_id          text PRIMARY KEY REFERENCES persona(persona_id) ON DELETE CASCADE,
  session_count       int  NOT NULL DEFAULT 0,
  last_session_at     timestamptz,
  last_sleep_pass_at  timestamptz,
  memory_seeded       bool NOT NULL DEFAULT false
);

CREATE TABLE IF NOT EXISTS persona_scenario (
  persona_id   text NOT NULL REFERENCES persona(persona_id) ON DELETE CASCADE,
  scenario_id  text NOT NULL,
  title        text NOT NULL,
  body         jsonb NOT NULL,
  PRIMARY KEY (persona_id, scenario_id)
);
