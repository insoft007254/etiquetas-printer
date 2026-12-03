# Instalación

## Base de datos

El esquema de referencia está en [`server/php-mysql/schema.sql`](../server/php-mysql/schema.sql). Puede instalarse en la base existente de la aplicación o en una base dedicada:

```sql
SOURCE /ruta/al/proyecto/server/php-mysql/schema.sql;
```

La cuenta SQL utilizada por PHP necesita permisos `SELECT`, `INSERT` y `UPDATE` sobre `label_print_jobs`. El agente de Windows no necesita, ni debe recibir, usuario o contraseña de MySQL.

## PHP y API

Requisitos:

- PHP 8.0+;
- extensión `pdo_mysql`;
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

Genera un token nuevo en el servidor y guárdalo fuera del repositorio. Ejemplo con PHP CLI:

```sh
php -r "echo bin2hex(random_bytes(32)), PHP_EOL;"
```

Despliega el contenido de `server/php-mysql/api/` en una ruta que termine, por ejemplo, en `/etiquetas/api/`. La URL que se configura en el agente debe ser la ruta base, sin el nombre de endpoint:

```text
https://tu-dominio.example/etiquetas/api
```

Prueba el servicio desde la misma PC que ejecutará el agente con el botón **Guardar y validar**. No configures la URL como HTTP ni publiques el puerto de MySQL. Para Nginx/IIS, impide el listado de directorios y limita el acceso a la configuración del servidor.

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
