# Impresoras y papel

El agente ofrece tres modos:

1. **Controlador de Windows**: usa el controlador gráfico instalado y el tamaño de página que reporte Windows. El tamaño configurado debe coincidir con el del trabajo.
2. **TSPL: etiqueta con espacio**: envía `SIZE`, `GAP`, `BITMAP` y `PRINT` en modo RAW. Úsalo solo en impresoras con firmware TSPL compatible.
3. **TSPL: papel continuo**: modo RAW con `GAP 0`; no se debe usar para etiquetas con separación.

Para rollo con separación:

- mide el ancho y la longitud de la cara adhesiva;
- mide el espacio entre etiquetas por separado;
- selecciona `TSPL: etiqueta con espacio` y configura cara y GAP;
- calibra con el rollo correcto cargado; el comando puede avanzar varias etiquetas;
- prueba una copia antes de mandar una tanda.

El agente inicia con un tamaño de cara de **50 × 25 mm**, que puedes cambiar en los campos de ancho y alto al seleccionar un modo TSPL. Cada dimensión debe estar entre 10 y 200 mm y debe corresponder al rollo cargado; el GAP se configura aparte (entre 0.1 y 20 mm). En modo controlador, el ancho y alto se envían con cada trabajo y deben coincidir con el tamaño de papel configurado en el driver. El controlador y el modelo de impresora pueden imponer límites adicionales.

La calibración TSPL envía `GAP <mm>,0` y `GAPDETECT`. Esta acción mueve el papel, por lo que requiere confirmación del operador. No la ejecutes si hay otra impresión en curso.

El modo TSPL del agente consulta los DPI mediante el controlador cuando puede. Si el contexto gráfico del driver AiYin E41 Pro no puede abrirse, usa su resolución nativa de 203 DPI; el envío final sigue pasando por la cola de impresión de Windows.

El driver de Windows puede ofrecer opciones adicionales de sensor, corte y tear-off. Esas opciones son específicas del modelo; el agente no puede detectar físicamente el sensor ni verificar qué medio está cargado.
