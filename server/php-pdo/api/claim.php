<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

require_once __DIR__ . '/bootstrap.php';
require_once dirname(__DIR__) . '/LabelJobQueue.php';

etiquetaApiPostOnly();
etiquetaApiAuthenticate();

$database = etiquetaApiDatabase();
try {
    $job = LabelJobQueue::claim($database);
    if ($job === null) {
        etiquetaApiResponder(200, ['estado' => 'ok', 'trabajo' => null]);
    }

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
    error_log('Cola de etiquetas: ' . $error->getMessage());
    etiquetaApiResponder(500, ['estado' => 'error', 'mensaje' => 'No se pudo obtener un trabajo de impresión.']);
}
