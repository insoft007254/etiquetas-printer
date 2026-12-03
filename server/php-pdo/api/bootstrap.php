<?php
// SPDX-License-Identifier: GPL-3.0-only

declare(strict_types=1);

function etiquetaApiResponder(int $status, array $response): void
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($response, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function etiquetaApiPostOnly(): void
{
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
        header('Allow: POST');
        etiquetaApiResponder(405, ['estado' => 'error', 'mensaje' => 'Método no permitido.']);
    }
}

function etiquetaApiAuthenticate(): void
{
    $expectedToken = getenv('ETIQUETAS_AGENT_TOKEN');
    $authorization = $_SERVER['HTTP_AUTHORIZATION']
        ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION']
        ?? '';

    if ($authorization === '' && function_exists('getallheaders')) {
        foreach (getallheaders() as $name => $value) {
            if (strtolower((string)$name) === 'authorization') {
                $authorization = (string)$value;
                break;
            }
        }
    }

    if (!is_string($expectedToken) || strlen($expectedToken) < 32) {
        etiquetaApiResponder(503, ['estado' => 'error', 'mensaje' => 'La autenticación del agente no está configurada.']);
    }
    if (!preg_match('/^Bearer\s+(.+)$/i', $authorization, $matches)) {
        etiquetaApiResponder(401, ['estado' => 'error', 'mensaje' => 'Token de agente no válido.']);
    }
    if (!hash_equals($expectedToken, trim($matches[1]))) {
        etiquetaApiResponder(401, ['estado' => 'error', 'mensaje' => 'Token de agente no válido.']);
    }
}

function etiquetaApiDatabase(): PDO
{
    static $database = null;
    if ($database instanceof \PDO) {
        return $database;
    }

    $dsn = getenv('ETIQUETAS_DSN');
    $username = getenv('ETIQUETAS_DB_USER');
    $password = getenv('ETIQUETAS_DB_PASSWORD');
    if (!is_string($dsn) || $dsn === '') {
        error_log('Falta configurar ETIQUETAS_DSN.');
        etiquetaApiResponder(503, ['estado' => 'error', 'mensaje' => 'La base de datos no está configurada.']);
    }

    $username = is_string($username) ? $username : '';
    $password = is_string($password) ? $password : '';
    try {
        $database = new \PDO($dsn, $username, $password, [
            \PDO::ATTR_ERRMODE => \PDO::ERRMODE_EXCEPTION,
            \PDO::ATTR_DEFAULT_FETCH_MODE => \PDO::FETCH_ASSOC,
            \PDO::ATTR_EMULATE_PREPARES => false,
        ]);
    } catch (Throwable $error) {
        error_log('No se pudo conectar a la base de datos de etiquetas: ' . $error->getMessage());
        etiquetaApiResponder(503, ['estado' => 'error', 'mensaje' => 'No se pudo conectar a la base de datos.']);
    }

    return $database;
}

function etiquetaApiReadJson(): array
{
    $body = file_get_contents('php://input');
    if ($body === false || strlen($body) > 8192) {
        etiquetaApiResponder(400, ['estado' => 'error', 'mensaje' => 'El cuerpo JSON no es válido.']);
    }

    $data = json_decode($body, true);
    if (!is_array($data) || json_last_error() !== JSON_ERROR_NONE) {
        etiquetaApiResponder(400, ['estado' => 'error', 'mensaje' => 'El cuerpo JSON no es válido.']);
    }

    return $data;
}
