<?php

// SPDX-License-Identifier: GPL-3.0-only
declare(strict_types=1);

use ProyectoEtiquetaPrinter\Server\LabelJobQueue;

require_once __DIR__ . '/../../server/php-mysql/LabelJobQueue.php';

/**
 * Call this from an application route only after that route has checked
 * authentication, print permission, request method, and CSRF.
 */
function enqueueApplicationLabel(
    PDO $database,
    string $pngBytes,
    int $copies,
    float $widthMm,
    float $heightMm,
    string $reference,
    string $userId
): int {
    return LabelJobQueue::enqueue(
        $database,
        $pngBytes,
        $copies,
        $widthMm,
        $heightMm,
        $reference,
        $userId
    );
}
