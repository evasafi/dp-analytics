-- Suggestions from the home page. A row holds the text, the kind of account it came from (or visitor) and the time.
-- It is never linked to a person.
CREATE TABLE IF NOT EXISTS feedback (
    id         bigserial PRIMARY KEY,
    message    text NOT NULL CHECK (char_length(message) BETWEEN 5 AND 2000),
    sender     text NOT NULL DEFAULT 'visitor' CHECK (sender IN ('visitor', 'analyst', 'admin', 'requester', 'supporter', 'verifier')),
    created_at timestamptz NOT NULL DEFAULT now(),
    read_at    timestamptz
);
GRANT SELECT, INSERT ON feedback TO dp_app;
GRANT UPDATE (read_at) ON feedback TO dp_app;
GRANT USAGE ON SEQUENCE feedback_id_seq TO dp_app;