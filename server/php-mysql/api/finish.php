<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

require_once __DIR__ . '/bootstrap.php';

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

$message = $status === 'failed' ? mb_substr($message, 0, 1000, 'UTF-8') : '';
$database = etiquetaApiDatabase();
$query = $database->prepare(
    "UPDATE label_print_jobs
     SET status = :status,
         error_message = :message,
         claimed_at = NULL,
         image_png = CASE WHEN :release_image = 1 THEN NULL ELSE image_png END
     WHERE id = :id AND status = 'processing'"
);
$query->execute([
    'status' => $status,
    'message' => $message,
    'release_image' => $status === 'printed' ? 1 : 0,
    'id' => $jobId,
]);

if ($query->rowCount() !== 1) {
    etiquetaApiResponder(409, ['estado' => 'error', 'mensaje' => 'El trabajo no está reservado o ya fue procesado.']);
}

etiquetaApiResponder(200, ['estado' => 'ok']);
