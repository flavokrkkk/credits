CREATE TABLE IF NOT EXISTS users (
    user_id TEXT   PRIMARY KEY,
    balance BIGINT NOT NULL DEFAULT 0 CHECK (balance >= 0)
);

CREATE TABLE IF NOT EXISTS generations (
    id         BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    TEXT        NOT NULL REFERENCES users (user_id),
    status     TEXT        NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending', 'done', 'failed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS operations (
    id            BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id       TEXT        NOT NULL REFERENCES users (user_id),
    kind          TEXT        NOT NULL CHECK (kind IN ('topup', 'charge', 'refund')),
    amount        BIGINT      NOT NULL,
    payment_id    TEXT        UNIQUE,
    generation_id BIGINT      REFERENCES generations (id),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (generation_id, kind)
);

CREATE INDEX IF NOT EXISTS operations_user_id_idx ON operations (user_id, id);
