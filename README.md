# ProyectoEtiquetaPrinter

Sistema abierto para enviar trabajos de impresión de etiquetas desde una aplicación web a una impresora conectada a una PC Windows, sin exponer la base de datos a Internet.

El proyecto contiene:

- Un agente local de Windows que consulta una API HTTPS, recibe PNG y los imprime con el controlador local o con comandos TSPL.
- Una especificación HTTP independiente del lenguaje y del motor de base de datos.
- Una implementación de referencia en PHP 8 con PDO, esquemas para MySQL/MariaDB, PostgreSQL y SQLite, y autenticación por token Bearer.
- Un adaptador PHP para encolar trabajos desde una ruta ya autenticada de cualquier aplicación web.
- Pruebas del agente y de la cola SQLite, además de documentación de la arquitectura y los adaptadores.

## Arquitectura

```text
Aplicación web (cualquier lenguaje)
    │ sesión, permisos y CSRF propios de la aplicación
    ▼
Adaptador de cola ── persiste un PNG en el motor elegido
    │
    ▼
API HTTPS (contrato común)
    ▲
    │ solicitudes salientes con Authorization: Bearer
Agente Windows ── cola/controlador local ── impresora de etiquetas
```

La aplicación web valida al usuario y crea un trabajo. El agente, instalado en la PC conectada a la impresora, consulta la API cada pocos segundos, reclama un trabajo y reporta `printed` o `failed`. La API nunca entrega credenciales de base de datos al agente. El lenguaje del servidor y el motor de datos quedan detrás de este contrato HTTP.

## Inicio rápido

### Servidor

1. Requisitos: PHP 8.0 o posterior con el driver PDO correspondiente, `gd` y `mbstring`, además de HTTPS.
2. Ejecuta el esquema de [`server/php-pdo/`](server/php-pdo/) que corresponda a MySQL/MariaDB, PostgreSQL o SQLite.
3. Configura las variables de entorno `ETIQUETAS_DSN`, `ETIQUETAS_DB_USER`, `ETIQUETAS_DB_PASSWORD` y `ETIQUETAS_AGENT_TOKEN` en PHP. Usa un token aleatorio de al menos 32 caracteres; no lo guardes en Git.
4. Publica únicamente los archivos de [`server/php-pdo/api/`](server/php-pdo/api/) bajo una ruta HTTPS, por ejemplo `https://tu-dominio.example/etiquetas/api/`.
5. En una ruta de servidor que ya valide sesión, permisos y CSRF, usa [`LabelJobQueue.php`](server/php-pdo/LabelJobQueue.php) para insertar el PNG. Consulta [`docs/INTEGRACION_WEB.md`](docs/INTEGRACION_WEB.md).

### PC Windows

1. Requisitos: Windows, Python 3.10+ para ejecutar desde código, controlador de impresora instalado y conexión HTTPS saliente al servidor. Para usar el ejecutable no hace falta instalar Python.
2. Desde `agent/`, instala dependencias para desarrollo:

   ```powershell
   py -m pip install -r requirements.txt
   py -m unittest discover -v
   py agent.py
   ```

3. En el agente, configura la URL base que termina en `/etiquetas/api`, el mismo token del servidor y la impresora local. El token se guarda únicamente en el perfil local de Windows.
4. Para compilar el ejecutable, consulta [`agent/build.bat`](agent/build.bat).

Guía completa: [`docs/INSTALACION.md`](docs/INSTALACION.md). Contrato HTTP: [`docs/API.md`](docs/API.md). Seguridad: [`docs/SEGURIDAD.md`](docs/SEGURIDAD.md).

## Integrar con cualquier aplicación web y base de datos

El agente no depende de un framework web ni de un motor de base de datos concreto. La integración debe:

1. autenticar al usuario en la propia aplicación y comprobar que tiene permiso para imprimir;
2. validar CSRF si la solicitud viene del navegador;
3. generar una imagen PNG de etiqueta y encolarla en el servidor mediante el adaptador de persistencia elegido;
4. configurar el agente con la URL y token de la API.

Un backend puede implementarse en PHP, Node.js, Python, Java/Spring Boot u otro lenguaje y usar MySQL/MariaDB, PostgreSQL, SQLite, SQL Server, Oracle u otro motor. Debe implementar el contrato descrito en [`docs/API.md`](docs/API.md) y persistir la cola con las garantías de concurrencia requeridas. La especificación intercambiable está en [`docs/openapi.yaml`](docs/openapi.yaml).

**Estado actual:** se incluye un adaptador PHP/PDO con esquemas para MySQL/MariaDB, PostgreSQL y SQLite. PostgreSQL aún requiere validación contra un servidor real. Los demás lenguajes y motores son compatibles a nivel de arquitectura, pero necesitan sus propios adaptadores y esquemas antes de considerarse implementados o probados. Consulta la [matriz de compatibilidad](docs/COMPATIBILIDAD.md). El token del agente nunca debe enviarse al navegador.

## Impresoras y medios

- **Controlador de Windows**: impresión a través del controlador configurado en Windows.
- **TSPL: etiqueta con espacio**: para impresoras cuyo firmware acepte TSPL; permite tamaño de cara y GAP.
- **TSPL: papel continuo**: para rollo continuo, sin GAP.

El tamaño inicial de la cara de la etiqueta en el agente es **50 × 25 mm**, pero no es fijo: puede ajustarse según el rollo y la impresora. En modo controlador, cada trabajo indica ancho y alto; en modo TSPL, se configuran localmente en el agente. Se admiten medidas de 10 a 200 mm por lado. Consulta [`docs/IMPRESORAS.md`](docs/IMPRESORAS.md) y [`docs/INTEGRACION_WEB.md`](docs/INTEGRACION_WEB.md).

La compatibilidad TSPL depende del firmware y del controlador; que el nombre del driver contenga AiYin, TSC o Seagull no garantiza que todos sus modelos implementen igual los comandos. Empieza con una copia y revisa [`docs/IMPRESORAS.md`](docs/IMPRESORAS.md).

## Pruebas

Las pruebas crean imágenes en memoria y simulan el envío RAW; no mandan trabajos a una impresora física:

```powershell
cd agent
py -m unittest discover -v
```

La prueba de cola PHP usa una base SQLite en memoria:

```powershell
php server/php-pdo/tests/sqlite_queue_test.php
```

Requiere PHP con `pdo_sqlite`, `gd` y `mbstring`.

## Licencia y publicación

GPL-3.0-only. Ver [`LICENSE`](LICENSE) y el identificador SPDX de cada archivo fuente.

Antes de publicar una copia derivada de una aplicación de una empresa, confirma que tienes autorización para publicar el código y revisa que no incluya secretos, datos de clientes ni configuración local. No incluyas `config.json`, `.env`, tokens, ejecutables o credenciales en el repositorio.
