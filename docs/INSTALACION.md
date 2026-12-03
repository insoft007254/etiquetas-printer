# Instalación

## Base de datos

Selecciona el esquema de [`server/php-pdo/`](../server/php-pdo/) que corresponda al motor. Puede instalarse en la base existente de la aplicación o en una base dedicada:

```sql
-- MySQL/MariaDB
SOURCE /ruta/al/proyecto/server/php-pdo/schema.mysql.sql;
```

Para PostgreSQL usa `schema.postgresql.sql`; para SQLite usa `schema.sqlite.sql`. La cuenta SQL utilizada por PHP necesita permisos `SELECT`, `INSERT` y `UPDATE` sobre `label_print_jobs`. El agente de Windows no necesita, ni debe recibir, credenciales de base de datos.

## PHP y API

Requisitos:

- PHP 8.0+;
- driver PDO para el motor elegido (`pdo_mysql`, `pdo_pgsql` o `pdo_sqlite`);
- extensiones `gd` (validación PNG) y `mbstring` (limitar mensajes de error);
- MySQL 8 o MariaDB compatible con transacciones InnoDB;
- certificado HTTPS válido en el host público.

Configura las variables de entorno del proceso PHP-FPM/Apache/IIS:

```text
ETIQUETAS_DSN=mysql:host=127.0.0.1;dbname=mi_aplicacion;charset=utf8mb4
ETIQUETAS_DB_USER=usuario_de_aplicacion
ETIQUETAS_DB_PASSWORD=secreto_de_base_de_datos
ETIQUETAS_AGENT_TOKEN=token_aleatorio_de_32_o_mas_caracteres
```

Ejemplos de DSN para otros motores:

```text
ETIQUETAS_DSN=pgsql:host=127.0.0.1;port=5432;dbname=mi_aplicacion
ETIQUETAS_DSN=sqlite:/ruta/absoluta/etiquetas.sqlite
```

Para SQLite, deja `ETIQUETAS_DB_USER` y `ETIQUETAS_DB_PASSWORD` vacíos y da al proceso PHP permisos de lectura/escritura sobre el archivo y su directorio.

Genera un token nuevo en el servidor y guárdalo fuera del repositorio. Ejemplo con PHP CLI:

```sh
php -r "echo bin2hex(random_bytes(32)), PHP_EOL;"
```

Despliega el contenido de `server/php-pdo/api/` en una ruta que termine, por ejemplo, en `/etiquetas/api/`. La URL que se configura en el agente debe ser la ruta base, sin el nombre de endpoint:

```text
https://tu-dominio.example/etiquetas/api
```

Prueba el servicio desde la misma PC que ejecutará el agente con el botón **Guardar y validar**. No configures la URL como HTTP ni publiques el puerto de la base de datos. Para Nginx/IIS, impide el listado de directorios y limita el acceso a la configuración del servidor.

## Agente de Windows desde código

Abre PowerShell en `agent/`:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m unittest discover -v
py agent.py
```

La configuración local se guarda en `%LOCALAPPDATA%\EtiquetasPrinters\config.json`. Ese archivo contiene el token: no lo compartas ni lo copies al repositorio.

Para compilar un ejecutable autocontenido, ejecuta `build.bat` desde `agent/`. El ejecutable de `dist/` no se versiona; compílalo para cada release.

## Despliegue en más de una PC

Instala el agente en cada PC conectada a una impresora, instala su driver y configura URL, token y cola local. Cada agente consume trabajos de la misma cola común; si necesitas asignar trabajos a impresoras diferentes, añade un campo de destino a la tabla y al contrato `claim.php` antes de usar varios agentes en paralelo.
