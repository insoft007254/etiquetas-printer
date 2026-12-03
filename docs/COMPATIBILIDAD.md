# Compatibilidad y adaptadores

## Arquitectura

El agente de Windows solo depende de la API HTTPS. No abre conexiones a la base de datos ni requiere que el servidor esté escrito en un lenguaje determinado. La aplicación web puede encolar el PNG directamente o delegar en un servicio interno; en ambos casos, el agente debe recibir el mismo contrato HTTP.

El formato de intercambio está definido en [`API.md`](API.md) y [`openapi.yaml`](openapi.yaml). Cada implementación del servidor debe proporcionar:

1. Las operaciones `check`, `claim` y `finish` con los mismos nombres de campos y estados.
2. Autenticación Bearer para el agente, transmitida únicamente por HTTPS.
3. Una cola durable que almacene PNG, copias, dimensiones, estado e intentos.
4. Una reclamación atómica: dos agentes no deben recibir accidentalmente el mismo trabajo.
5. Recuperación de trabajos atascados y confirmación de los estados `printed` y `failed`.

Los nombres de las rutas actuales terminan en `.php` para conservar compatibilidad con el agente existente. Cualquier framework puede publicarlas como rutas normales; no se necesita ejecutar PHP para implementar el contrato.

## Estado de implementaciones

| Servidor / base de datos | Estado |
| --- | --- |
| PHP + MySQL | Implementación de referencia disponible |
| PHP + MariaDB | Implementación de referencia disponible; compatible con el esquema MySQL/InnoDB usado |
| PHP + PostgreSQL | Adaptador y esquema incluidos; pendiente validar en un servidor PostgreSQL real |
| PHP + SQLite 3.35+ | Adaptador y esquema incluidos; validación local realizada con SQLite 3.39 |
| PHP + SQL Server | Pendiente: esquema, bloqueo y driver `pdo_sqlsrv` |
| PHP + Oracle | Pendiente: esquema, bloqueo y driver Oracle para PDO |
| Node.js/TypeScript, Python, Java/Spring Boot | Pendiente: implementar las mismas operaciones HTTP |

Una combinación no debe marcarse como compatible solo porque el driver de conexión exista. También deben validarse migraciones, escritura/lectura de PNG binario, reclamación concurrente, recuperación de trabajos y manejo de errores.

## Diferencias por motor

Los tipos binarios, columnas autoincrementales, fechas y bloqueos no son idénticos entre motores. En particular, el `SELECT ... FOR UPDATE` de MySQL no se debe copiar sin cambios a SQLite o SQL Server. Cada adaptador debe incluir su esquema y las consultas de cola propias del motor, o usar una capa de persistencia que traduzca esas operaciones. El adaptador SQLite usa `UPDATE ... RETURNING`, disponible desde SQLite 3.35.

Oracle es viable, pero requiere más trabajo de validación que MySQL/PostgreSQL/SQLite: instalar el driver correspondiente, comprobar el manejo de BLOB y secuencias/identidades, y adaptar el bloqueo y las fechas. No es una limitación del protocolo HTTP.

## Añadir un adaptador

1. Implementa las tres operaciones del contrato sin cambiar el JSON recibido por el agente.
2. Añade el esquema y la configuración específica de la base de datos.
3. Mantén la autorización del usuario final en la aplicación web; el token del agente no sustituye sesión, permisos ni CSRF.
4. Comprueba con pruebas que dos reclamaciones concurrentes no devuelvan el mismo trabajo.
5. Documenta qué versiones de lenguaje, framework, driver y base de datos fueron probadas.

La carpeta `server/php-pdo/` contiene la implementación PHP y esquemas específicos para MySQL/MariaDB, PostgreSQL y SQLite. No es el modelo obligatorio de almacenamiento para otros stacks.
