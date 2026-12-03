# Integración desde una aplicación web

La autorización del usuario final pertenece a la aplicación web. No publiques una ruta de encolado anónima ni entregues el token del agente al navegador.

## PHP: llamar al adaptador desde una ruta protegida

El adaptador [`server/php-pdo/LabelJobQueue.php`](../server/php-pdo/LabelJobQueue.php) inserta trabajos con consultas preparadas. También hay un ejemplo reutilizable en [`examples/php/enqueue_from_authenticated_route.php`](../examples/php/enqueue_from_authenticated_route.php). Llama a su método **solo después** de validar la sesión, permisos y CSRF propios de tu aplicación:

```php
use ProyectoEtiquetaPrinter\Server\LabelJobQueue;

require_once '/ruta/segura/ProyectoEtiquetaPrinter/server/php-pdo/LabelJobQueue.php';

// Tu ruta debe validar antes: POST, usuario autenticado, permiso de impresión y CSRF.
$pdo = new PDO(
    getenv('ETIQUETAS_DSN'),
    getenv('ETIQUETAS_DB_USER'),
    getenv('ETIQUETAS_DB_PASSWORD'),
    [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]
);

$png = file_get_contents($rutaPngGenerado);
$anchoMm = 50.0; // Valor inicial de ejemplo; ajústalo a la etiqueta utilizada.
$altoMm = 25.0;
$trabajoId = LabelJobQueue::enqueue(
    $pdo,
    $png,
    $copiasSolicitadas,
    $anchoMm,
    $altoMm,
    'orden:1145/detalle:674',
    (string)$usuarioId
);
```

`$anchoMm` y `$altoMm` son las dimensiones físicas de la cara adhesiva, en milímetros; puedes asignarles las medidas que necesites entre 10 y 200 mm por lado. Los valores 50 × 25 mm del ejemplo son solo iniciales. En modo controlador se envían con cada trabajo y el tamaño de papel del driver debe coincidir. En modo TSPL, el agente usa sus dimensiones locales configuradas (50 × 25 mm por defecto), por lo que ajusta esos campos en el agente. El GAP de las etiquetas separadas se configura aparte.

`$rutaPngGenerado` representa la etiqueta generada por tu aplicación; no debe venir de una ruta arbitraria del cliente. El adaptador valida que sea PNG y limita el tamaño de imagen a 2 MiB.

La respuesta a la interfaz de usuario puede confirmar que el trabajo fue encolado:

```php
http_response_code(202);
header('Content-Type: application/json; charset=utf-8');
echo json_encode(['estado' => 'ok', 'trabajo_id' => $trabajoId]);
```

El estado `202` significa **encolado**, no que la impresora ya haya terminado. Para mostrar estados, consulta `label_print_jobs` desde una ruta autorizada de tu aplicación; no expongas directamente la API privada del agente.

## Otros lenguajes y frameworks

Un backend de cualquier tecnología puede implementar las rutas del [contrato HTTP](API.md) y persistir el trabajo en la base de datos que use la aplicación. La tabla y los tipos concretos varían por motor; los campos lógicos mínimos son:

- `image_png`: bytes de una imagen PNG;
- `copies`: copias entre 1 y 100;
- `width_mm`, `height_mm`: dimensiones físicas de la cara de la etiqueta.

Los campos `client_reference` y `created_by` son opcionales y sirven para relacionar el trabajo con el dominio de la aplicación. No se requieren `compra_id` ni `detalle_id`.

No insertes el trabajo desde JavaScript directamente en la base de datos. El navegador debe llamar a una ruta autenticada del backend; el backend encola después de sus controles de acceso. La implementación PHP/MySQL incluida es de referencia, no un requisito para los demás stacks.
