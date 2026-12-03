-- SPDX-License-Identifier: GPL-3.0-only
CREATE TABLE IF NOT EXISTS label_print_jobs (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    image_png MEDIUMBLOB NOT NULL,
    copies SMALLINT UNSIGNED NOT NULL,
    width_mm DECIMAL(6,2) NOT NULL,
    height_mm DECIMAL(6,2) NOT NULL,
    client_reference VARCHAR(191) NULL,
    created_by VARCHAR(191) NULL,
    status ENUM('pending', 'processing', 'printed', 'failed') NOT NULL DEFAULT 'pending',
    attempts SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    claimed_at DATETIME NULL,
    error_message VARCHAR(1000) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_label_jobs_queue (status, id),
    KEY idx_label_jobs_claim (status, claimed_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
