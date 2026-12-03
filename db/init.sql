CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    input JSONB NOT NULL,
    class_id INT NOT NULL,
    label TEXT NOT NULL,
    latency_ms FLOAT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_predictions_created_at
    ON predictions (created_at DESC);
