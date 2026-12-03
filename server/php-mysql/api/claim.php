<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

require_once __DIR__ . '/bootstrap.php';

etiquetaApiPostOnly();
etiquetaApiAuthenticate();

$database = etiquetaApiDatabase();
try {
    $database->beginTransaction();
    $query = $database->query(
        "SELECT id, image_png, copies, width_mm, height_mm
         FROM label_print_jobs
         WHERE status = 'pending'
            OR (status = 'processing' AND claimed_at < DATE_SUB(NOW(), INTERVAL 30 MINUTE))
         ORDER BY id ASC
         LIMIT 1
         FOR UPDATE"
    );
    $job = $query->fetch();
    if ($job === false) {
        $database->commit();
        etiquetaApiResponder(200, ['estado' => 'ok', 'trabajo' => null]);
    }

    $update = $database->prepare(
        "UPDATE label_print_jobs
         SET status = 'processing', claimed_at = NOW(), attempts = attempts + 1, error_message = NULL
         WHERE id = :id"
    );
    $update->execute(['id' => (int)$job['id']]);
    if ($update->rowCount() !== 1) {
        throw new \RuntimeException('No se pudo reservar el trabajo.');
    }
    $database->commit();

    etiquetaApiResponder(200, [
        'estado' => 'ok',
        'trabajo' => [
            'id' => (int)$job['id'],
            'imagen_base64' => base64_encode($job['image_png']),
            'copias' => (int)$job['copies'],
            'ancho_mm' => (float)$job['width_mm'],
            'alto_mm' => (float)$job['height_mm'],
        ],
    ]);
} catch (\Throwable $error) {
    if ($database->inTransaction()) {
        $database->rollBack();
    }
    error_log('Cola de etiquetas: ' . $error->getMessage());
    etiquetaApiResponder(500, ['estado' => 'error', 'mensaje' => 'No se pudo obtener un trabajo de impresión.']);
}
