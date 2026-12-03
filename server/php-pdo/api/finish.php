<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

require_once __DIR__ . '/bootstrap.php';
require_once dirname(__DIR__) . '/LabelJobQueue.php';

etiquetaApiPostOnly();
etiquetaApiAuthenticate();
$data = etiquetaApiReadJson();

$jobId = filter_var($data['trabajo_id'] ?? null, FILTER_VALIDATE_INT);
$status = $data['estado'] ?? null;
$message = $data['mensaje'] ?? '';
if (
    $jobId === false
    || $jobId === null
    || $jobId < 1
    || !in_array($status, ['printed', 'failed'], true)
    || !is_string($message)
) {
    etiquetaApiResponder(422, ['estado' => 'error', 'mensaje' => 'El resultado del trabajo no es válido.']);
}

$database = etiquetaApiDatabase();
if (!LabelJobQueue::finish($database, $jobId, $status, $message)) {
    etiquetaApiResponder(409, ['estado' => 'error', 'mensaje' => 'El trabajo no está reservado o ya fue procesado.']);
}

etiquetaApiResponder(200, ['estado' => 'ok']);
