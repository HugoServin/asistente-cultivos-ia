# Arquitectura implementada del asistente de cultivos

## Objetivo y despliegue

La aplicación apoya el registro de cultivos microalgales y ensayos vegetales, la consulta de mediciones y la asociación confirmada de predicciones de hojas de jitomate. Se conserva la arquitectura Streamlit–Flask–chatbot NLP–agente–visión.

- Interfaz: https://asistente-cultivos-hugoservin.streamlit.app/
- Código: https://github.com/HugoServin/asistente-cultivos-ia
- Origen Flask: Codespace existente, comunicado mediante Cloudflare Tunnel. Su URL temporal puede cambiar al reiniciar el túnel. El origen debe permanecer activo.

```mermaid
flowchart TD
 U[Usuario] --> S[Streamlit Community Cloud]
 S <-->|HTTPS y clave del servicio| T[Cloudflare Tunnel]
 T <-->|HTTP local| F[API Flask]
 F <--> A[Agente con estado]
 A <--> N[TF-IDF y SVM]
 A <--> V[ResNet50 de jitomate]
 A <--> R[Registros y bitácora en disco]
 F <-->|Clave de recuperación| R
 R --> E[Excel de tres hojas]
 E --> S
 F --> M[Errores y métricas]
```

El agente aplica reglas y mantiene un estado de diálogo; no utiliza un LLM ni planificación deliberativa. Se comparte la inferencia entre sesiones, mientras cada espacio de registros tiene su propio bloqueo. Se mantiene un único proceso Gunicorn con cuatro hilos; no se admite aumentar workers sin cambiar la coordinación de escritura.

## Coordinación

| Prioridad | Condición | Acción |
|---|---|---|
| 1 | Predicción pendiente | Esperar confirmación o descarte |
| 2 | Esperando imagen | Validar archivo, clasificar o cancelar |
| 3 | Intención libre pendiente | Confirmar antes de ejecutar |
| 4 | Revisión de identificación visual | Guardar o regresar a captura |
| 5 | Campo experimental pendiente | Validar entrada y pedir siguiente campo |
| 6 | Inicio o menú | Resolver comando exacto o invocar SVM |

El chatbot procesa texto y reconoce intenciones. El agente decide si solicita otro campo, guarda, consulta o invoca visión. ResNet50 devuelve categoría, puntuaciones y huella del modelo; el agente solicita confirmación antes de asociar el resultado. Las decisiones se registran en la bitácora.

## Finalización de registros

Microalgal y vegetal conservan las fichas, unidades, réplicas técnicas, validaciones y correcciones originales. Al guardar se muestra éxito e ID corto; se ofrecen nuevo registro, consulta, Excel y menú principal. No se abre una carga de imagen al terminar una captura experimental.

La ruta visual anterior sigue disponible: nuevo → fecha → analizar imagen → identificación → revisión → guardar → cargar fotografía → propuesta → confirmar o descartar. **No se ha implementado selección automática de dominio ni clasificación de A. maxima**; véase [viabilidad y condiciones de activación](viabilidad_arthrospira.md).

## Persistencia y recuperación

Los archivos residen en `DATA_DIR` (por defecto `datos_web` bajo `/workspaces/asistente-cultivos-ia`). Cada clave aleatoria de 256 bits identifica un espacio mediante SHA-256; la clave no se guarda en texto plano en el directorio ni se publica. Streamlit permite descargarla y enviarla a `POST /sessions/recover` desde otra sesión. Una petición con una clave de sesión válida permite reconstruir el agente después de reiniciar Flask, conservando los registros confirmados.

Se mantienen los JSON existentes y sus IDs. Leer un respaldo durante la recuperación no lo reescribe. Las escrituras de registros utilizan reemplazo atómico; las operaciones HTTP identificadas pueden repetirse sin volver a ejecutarse. La validación previa evita duplicados de unidad/ciclo/fecha/muestra. Esta protección no constituye una transacción distribuida frente a una caída entre el guardado y la escritura de su recibo.

Los borradores usan el mecanismo existente `recuperar captura`. La conversación visible y las predicciones sin confirmar no se restauran automáticamente. Los espacios antiguos cuyos usuarios perdieron la clave no se mezclan ni se exponen públicamente; sus archivos se conservan para recuperación administrada.

## Exportación

`GET /export.xlsx` devuelve un libro con **Microalgal**, **Vegetal** y **Análisis visual**, incluso si alguna hoja no contiene registros. Una fila representa una medición técnica; también se incluyen parámetros pendientes, sin inventar ceros ni promedios. Las columnas conservan identificadores, fechas, unidades, contexto, estados y resultados. Las extensiones anidadas del protocolo se conservan como texto JSON. El texto de usuario se escribe como texto, nunca como fórmula.

`GET /export` conserva el respaldo ZIP y añade el libro integral. Excluye archivos temporales, el marcador de sesión y los recibos internos de operaciones. Las bitácoras del respaldo contienen información de la interacción y deben tratarse como datos personales del usuario.

## Límites operativos

El disco de `/workspaces` persiste al detener/reanudar el mismo Codespace. Eliminar el Codespace elimina sus datos: se recomienda conservar el ZIP descargado. No es una base de datos administrada con redundancia ni una garantía de servicio permanente. La clave de recuperación actúa como acceso al espacio; no debe aparecer en videos ni capturas. El sistema sigue requiriendo evaluación de carga, gestión de usuarios y retención antes de un uso institucional.

Referencia de infraestructura: [ciclo de vida de GitHub Codespaces](https://docs.github.com/en/codespaces/about-codespaces/understanding-the-codespace-lifecycle).
