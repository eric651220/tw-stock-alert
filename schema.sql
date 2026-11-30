CREATE TABLE IF NOT EXISTS stocks (
    symbol      VARCHAR(10) PRIMARY KEY,
    name        VARCHAR(50) NOT NULL,
    market      VARCHAR(10) NOT NULL CHECK (market IN ('TWSE', 'TPEX')),
    industry    VARCHAR(50),
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS daily_kbars (
    symbol      VARCHAR(10) NOT NULL REFERENCES stocks(symbol) ON DELETE CASCADE,
    trade_date  DATE NOT NULL,
    open_price  NUMERIC(10, 2) NOT NULL,
    high_price  NUMERIC(10, 2) NOT NULL,
    low_price   NUMERIC(10, 2) NOT NULL,
    close_price NUMERIC(10, 2) NOT NULL,
    volume      BIGINT NOT NULL,
    foreign_net BIGINT,
    trust_net   BIGINT,
    PRIMARY KEY (symbol, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_daily_kbars_date ON daily_kbars (trade_date DESC);

CREATE TABLE IF NOT EXISTS alert_rules (
    id                BIGSERIAL PRIMARY KEY,
    symbol            VARCHAR(10) NOT NULL REFERENCES stocks(symbol) ON DELETE CASCADE,
    rule_name         VARCHAR(100) NOT NULL,
    rule_type         VARCHAR(30) NOT NULL,
    params            JSONB NOT NULL DEFAULT '{}'::jsonb,
    channel           VARCHAR(20) NOT NULL DEFAULT 'LINE',
    cooldown_minutes  INT NOT NULL DEFAULT 240,
    is_active         BOOLEAN NOT NULL DEFAULT TRUE,
    last_triggered_at TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_alert_rules_active ON alert_rules (is_active, symbol);

CREATE TABLE IF NOT EXISTS notification_logs (
    id              BIGSERIAL PRIMARY KEY,
    rule_id         BIGINT NOT NULL REFERENCES alert_rules(id) ON DELETE CASCADE,
    symbol          VARCHAR(10) NOT NULL REFERENCES stocks(symbol) ON DELETE CASCADE,
    triggered_price NUMERIC(10, 2) NOT NULL,
    snapshot        JSONB,
    message         TEXT NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'SENT',
    error_detail    TEXT,
    triggered_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_notification_logs_time ON notification_logs (triggered_at DESC);
