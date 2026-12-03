<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

namespace ProyectoEtiquetaPrinter\Server;

use InvalidArgumentException;
use PDO;

final class LabelJobQueue
{
    public static function claim(PDO $database): ?array
    {
        $driver = $database->getAttribute(PDO::ATTR_DRIVER_NAME);
        if ($driver === 'sqlite') {
            $query = $database->query(
                "UPDATE label_print_jobs
                 SET status = 'processing',
                     claimed_at = CURRENT_TIMESTAMP,
                     attempts = attempts + 1,
                     error_message = NULL,
                     updated_at = CURRENT_TIMESTAMP
                 WHERE id = (
                     SELECT id
                     FROM label_print_jobs
                     WHERE status = 'pending'
                        OR (status = 'processing' AND claimed_at < datetime('now', '-30 minutes'))
                     ORDER BY id ASC
                     LIMIT 1
                 )
                 RETURNING id, image_png, copies, width_mm, height_mm"
            );
            $job = $query->fetch();
            return $job === false ? null : $job;
        }

        if (!in_array($driver, ['mysql', 'pgsql'], true)) {
            throw new \RuntimeException('El driver PDO no está soportado por este adaptador: ' . $driver);
        }

        $database->beginTransaction();
        try {
            $staleCondition = $driver === 'pgsql'
                ? "claimed_at < CURRENT_TIMESTAMP - INTERVAL '30 minutes'"
                : 'claimed_at < DATE_SUB(CURRENT_TIMESTAMP, INTERVAL 30 MINUTE)';
            $lockClause = $driver === 'pgsql' ? 'FOR UPDATE SKIP LOCKED' : 'FOR UPDATE';
            $query = $database->query(
                "SELECT id, image_png, copies, width_mm, height_mm
                 FROM label_print_jobs
                 WHERE status = 'pending'
                    OR (status = 'processing' AND {$staleCondition})
                 ORDER BY id ASC
                 LIMIT 1
                 {$lockClause}"
            );
            $job = $query->fetch();
            if ($job === false) {
                $database->commit();
                return null;
            }

            $update = $database->prepare(
                "UPDATE label_print_jobs
                 SET status = 'processing',
                     claimed_at = CURRENT_TIMESTAMP,
                     attempts = attempts + 1,
                     error_message = NULL,
                     updated_at = CURRENT_TIMESTAMP
                 WHERE id = :id"
            );
            $update->execute(['id' => (int)$job['id']]);
            if ($update->rowCount() !== 1) {
                throw new \RuntimeException('No se pudo reservar el trabajo.');
            }
            $database->commit();

            return $job;
        } catch (\Throwable $error) {
            if ($database->inTransaction()) {
                $database->rollBack();
            }
            throw $error;
        }
    }

    public static function enqueue(
        PDO $database,
        string $png,
        int $copies,
        float $widthMm,
        float $heightMm,
        ?string $clientReference = null,
        ?string $createdBy = null
    ): int {
        if ($copies < 1 || $copies > 100) {
            throw new InvalidArgumentException('La cantidad debe estar entre 1 y 100.');
        }
        if (
            !is_finite($widthMm)
            || !is_finite($heightMm)
            || $widthMm < 10
            || $widthMm > 200
            || $heightMm < 10
            || $heightMm > 200
        ) {
            throw new InvalidArgumentException('Las dimensiones deben estar entre 10 y 200 mm.');
        }
        if ($png === '' || strlen($png) > 2 * 1024 * 1024) {
            throw new InvalidArgumentException('El PNG debe tener entre 1 byte y 2 MiB.');
        }

        $imageInfo = getimagesizefromstring($png);
        if ($imageInfo === false || ($imageInfo['mime'] ?? '') !== 'image/png') {
            throw new InvalidArgumentException('El contenido enviado no es una imagen PNG válida.');
        }
        if ($clientReference !== null && strlen($clientReference) > 191) {
            throw new InvalidArgumentException('La referencia no puede superar 191 bytes.');
        }
        if ($createdBy !== null && strlen($createdBy) > 191) {
            throw new InvalidArgumentException('El usuario no puede superar 191 bytes.');
        }

        $driver = $database->getAttribute(PDO::ATTR_DRIVER_NAME);
        $returnId = $driver === 'pgsql' ? ' RETURNING id' : '';
        $statement = $database->prepare(
            'INSERT INTO label_print_jobs
                (image_png, copies, width_mm, height_mm, client_reference, created_by)
             VALUES
                (:image_png, :copies, :width_mm, :height_mm, :client_reference, :created_by)'
            . $returnId
        );
        $statement->bindValue(':image_png', $png, PDO::PARAM_LOB);
        $statement->bindValue(':copies', $copies, PDO::PARAM_INT);
        $statement->bindValue(':width_mm', $widthMm);
        $statement->bindValue(':height_mm', $heightMm);
        $statement->bindValue(':client_reference', $clientReference);
        $statement->bindValue(':created_by', $createdBy);
        $statement->execute();

        return $driver === 'pgsql'
            ? (int)$statement->fetchColumn()
            : (int)$database->lastInsertId();
    }

    public static function finish(
        PDO $database,
        int $jobId,
        string $status,
        string $message
    ): bool {
        if ($jobId < 1 || !in_array($status, ['printed', 'failed'], true)) {
            throw new InvalidArgumentException('El resultado del trabajo no es válido.');
        }

        $message = $status === 'failed' ? mb_substr($message, 0, 1000, 'UTF-8') : '';
        $imageUpdate = $status === 'printed' ? 'image_png = NULL,' : '';
        $query = $database->prepare(
            "UPDATE label_print_jobs
             SET status = :status,
                 error_message = :message,
                 claimed_at = NULL,
                 {$imageUpdate}
                 updated_at = CURRENT_TIMESTAMP
             WHERE id = :id AND status = 'processing'"
        );
        $query->execute([
            'status' => $status,
            'message' => $message,
            'id' => $jobId,
        ]);

        return $query->rowCount() === 1;
    }
}
