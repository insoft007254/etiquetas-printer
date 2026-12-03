-- SPDX-License-Identifier: GPL-3.0-only
CREATE TABLE IF NOT EXISTS label_print_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    image_png BLOB,
    copies INTEGER NOT NULL CHECK (copies BETWEEN 1 AND 100),
    width_mm NUMERIC NOT NULL CHECK (width_mm BETWEEN 10 AND 200),
    height_mm NUMERIC NOT NULL CHECK (height_mm BETWEEN 10 AND 200),
    client_reference TEXT,
    created_by TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processing', 'printed', 'failed')),
    attempts INTEGER NOT NULL DEFAULT 0,
    claimed_at TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_label_jobs_queue ON label_print_jobs (status, id);
CREATE INDEX IF NOT EXISTS idx_label_jobs_claim ON label_print_jobs (status, claimed_at);
