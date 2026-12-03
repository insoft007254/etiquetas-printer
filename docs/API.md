# Contrato HTTP de la API

La API se sirve exclusivamente por HTTPS y usa JSON UTF-8. Todas las rutas son `POST` y requieren:

Este contrato es independiente del lenguaje del servidor y del motor de base de datos. La especificación OpenAPI está en [`openapi.yaml`](openapi.yaml); la implementación disponible actualmente es PHP + MySQL/MariaDB.

```http
Authorization: Bearer <ETIQUETAS_AGENT_TOKEN>
Content-Type: application/json
Accept: application/json
```

No habilites CORS para el agente: es una aplicación de escritorio que hace solicitudes servidor-a-servidor desde Windows.

Los nombres actuales de ruta terminan en `.php` por compatibilidad con la implementación de referencia. Son rutas HTTP, no una exigencia de usar PHP: cualquier servidor puede mapearlas a sus controladores. Si se publican rutas alternativas, deben conservarse estas rutas mientras las versiones actuales del agente las utilicen.

## `POST /check.php`

Verifica conectividad y token. Cuerpo: `{}`.

```json
{"estado":"ok","servicio":"etiquetas"}
```

## `POST /claim.php`

Reclama atómicamente el trabajo pendiente más antiguo. Cuerpo: `{}`.

Sin trabajo:

```json
{"estado":"ok","trabajo":null}
```

Con trabajo:

```json
{
  "estado": "ok",
  "trabajo": {
    "id": 123,
    "imagen_base64": "<PNG codificado en base64>",
    "copias": 2,
    "ancho_mm": 50,
    "alto_mm": 25
  }
}
```

`imagen_base64` debe decodificar a PNG. `ancho_mm` y `alto_mm` son las dimensiones físicas de la cara adhesiva, no del espacio entre etiquetas; cada lado debe estar entre 10 y 200 mm. El ejemplo usa 50 × 25 mm, pero el tamaño se puede ajustar según la etiqueta y la impresora.

El agente valida `copias` (1–100) y las dimensiones antes de imprimir. En modo **Controlador de Windows**, usa las dimensiones de cada trabajo y el tamaño de papel configurado en el controlador debe coincidir. En modo **TSPL**, usa el ancho y alto configurados localmente en el agente (50 × 25 mm por defecto), en lugar de las dimensiones del trabajo; configura allí el tamaño requerido. Para etiquetas con separación, el GAP se configura por separado.

La API marca el trabajo como `processing`, establece `claimed_at` e incrementa `attempts`. Un trabajo atascado en `processing` puede volver a estar disponible después del tiempo de recuperación configurado en `claim.php` (30 minutos por defecto).

## `POST /finish.php`

Confirma un trabajo reclamado:

```json
{"trabajo_id":123,"estado":"printed","mensaje":""}
```

O reporta un error:

```json
{"trabajo_id":123,"estado":"failed","mensaje":"Detalle del error local"}
```

`estado` solo acepta `printed` o `failed`. Al marcarlo `printed`, la API libera el PNG almacenado; los trabajos fallidos conservan la imagen para diagnóstico. El endpoint solo actualiza trabajos en `processing`.

## Estados HTTP

- `200`: operación correcta.
- `400`: JSON inválido.
- `401`: token ausente o incorrecto.
- `405`: método distinto de POST.
- `409`: trabajo sin reclamar o ya finalizado.
- `422`: valores de trabajo inválidos.
- `500`: error interno; el detalle se escribe en el log del servidor, no se revela al cliente.
- `503`: token o conexión del servidor no configurados.

Las respuestas de error usan `{"estado":"error","mensaje":"..."}`.
