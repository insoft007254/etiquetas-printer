<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

require_once dirname(__DIR__) . '/LabelJobQueue.php';

function expectQueueCondition(bool $condition, string $message): void
{
    if (!$condition) {
        throw new RuntimeException($message);
    }
}

$database = new PDO('sqlite::memory:');
$database->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
$database->exec(file_get_contents(dirname(__DIR__) . '/schema.sqlite.sql'));

$image = imagecreatetruecolor(2, 2);
ob_start();
imagepng($image);
$png = ob_get_clean();
imagedestroy($image);

$firstId = ProyectoEtiquetaPrinter\Server\LabelJobQueue::enqueue(
    $database,
    $png,
    2,
    50.0,
    25.0,
    'test-printed',
    'test-user'
);
$firstJob = ProyectoEtiquetaPrinter\Server\LabelJobQueue::claim($database);
expectQueueCondition($firstJob !== null && (int)$firstJob['id'] === $firstId, 'Pending job was not claimed.');
expectQueueCondition((int)$firstJob['copies'] === 2, 'Claimed job copies do not match.');
expectQueueCondition(
    ProyectoEtiquetaPrinter\Server\LabelJobQueue::finish($database, $firstId, 'printed', ''),
    'Claimed job could not be finished.'
);

$printed = $database->query(
    'SELECT status, image_png IS NULL AS image_released FROM label_print_jobs WHERE id = ' . $firstId
)->fetch(PDO::FETCH_ASSOC);
expectQueueCondition(
    $printed['status'] === 'printed' && (int)$printed['image_released'] === 1,
    'Printed job image was not released: ' . var_export($printed, true)
);
expectQueueCondition(ProyectoEtiquetaPrinter\Server\LabelJobQueue::claim($database) === null, 'Finished job was claimed again.');

$failedId = ProyectoEtiquetaPrinter\Server\LabelJobQueue::enqueue($database, $png, 1, 50.0, 25.0);
expectQueueCondition(ProyectoEtiquetaPrinter\Server\LabelJobQueue::claim($database) !== null, 'Second pending job was not claimed.');
expectQueueCondition(
    ProyectoEtiquetaPrinter\Server\LabelJobQueue::finish($database, $failedId, 'failed', 'test failure'),
    'Failed job could not be finished.'
);
$failed = $database->query(
    'SELECT status, image_png IS NOT NULL AS image_retained FROM label_print_jobs WHERE id = ' . $failedId
)->fetch(PDO::FETCH_ASSOC);
expectQueueCondition($failed['status'] === 'failed' && (int)$failed['image_retained'] === 1, 'Failed job image was not retained.');

$staleId = ProyectoEtiquetaPrinter\Server\LabelJobQueue::enqueue($database, $png, 1, 50.0, 25.0);
$staleJob = ProyectoEtiquetaPrinter\Server\LabelJobQueue::claim($database);
expectQueueCondition($staleJob !== null && (int)$staleJob['id'] === $staleId, 'Third pending job was not claimed.');
$database->exec("UPDATE label_print_jobs SET claimed_at = datetime('now', '-31 minutes') WHERE id = {$staleId}");
$reclaimedJob = ProyectoEtiquetaPrinter\Server\LabelJobQueue::claim($database);
expectQueueCondition($reclaimedJob !== null && (int)$reclaimedJob['id'] === $staleId, 'Stale job was not reclaimed.');
$attempts = $database->query(
    'SELECT attempts FROM label_print_jobs WHERE id = ' . $staleId
)->fetchColumn();
expectQueueCondition((int)$attempts === 2, 'Stale job attempt count was not incremented.');

echo "SQLite queue tests passed.\n";
