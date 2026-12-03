<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

namespace ProyectoEtiquetaPrinter\Server;

use InvalidArgumentException;
use PDO;

final class LabelJobQueue
{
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

        $statement = $database->prepare(
            'INSERT INTO label_print_jobs
                (image_png, copies, width_mm, height_mm, client_reference, created_by)
             VALUES
                (:image_png, :copies, :width_mm, :height_mm, :client_reference, :created_by)'
        );
        $statement->bindValue(':image_png', $png, PDO::PARAM_LOB);
        $statement->bindValue(':copies', $copies, PDO::PARAM_INT);
        $statement->bindValue(':width_mm', $widthMm);
        $statement->bindValue(':height_mm', $heightMm);
        $statement->bindValue(':client_reference', $clientReference);
        $statement->bindValue(':created_by', $createdBy);
        $statement->execute();

        return (int)$database->lastInsertId();
    }
}
