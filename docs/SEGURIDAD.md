# Seguridad

- Usa HTTPS con certificado válido; el agente rechaza URLs que no empiecen con `https://`.
- Genera un token independiente y aleatorio de al menos 32 caracteres. No lo incluyas en código, documentación, capturas, issues ni Git.
- Configura secretos como variables del entorno del servicio PHP. No guardes `.env`, configuración local, claves privadas ni `config.json` en el repositorio.
- El token autoriza al agente a reclamar y cerrar trabajos. Limita el acceso a la cuenta de Windows que ejecuta el agente y rota el token si se expone.
- No abras ni publiques el puerto de MySQL para conectar agentes. Solo el backend debe acceder a la base de datos; el agente hace solicitudes HTTPS salientes.
- No entregues el token Bearer al navegador. Protege la acción de encolado con autenticación, permisos y CSRF propios del sitio.
- Limita el tamaño de las imágenes y cantidad de copias; revisa la política de retención de trabajos fallidos, que conservan el PNG para diagnóstico.
- El agente imprime el PNG recibido. Trata la cola y la API como datos de confianza controlada; solo usuarios autorizados deben poder encolar contenido.
- Antes de abrir públicamente un fork de otra aplicación, confirma los derechos de publicación y revisa el repositorio por secretos y datos sensibles.

Para reportar una vulnerabilidad, no publiques tokens ni muestras que contengan etiquetas o datos de clientes en un issue público; contacta al mantenedor del repositorio por un canal privado.
