<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

require_once __DIR__ . '/bootstrap.php';

etiquetaApiPostOnly();
etiquetaApiAuthenticate();
etiquetaApiResponder(200, ['estado' => 'ok', 'servicio' => 'etiquetas']);
