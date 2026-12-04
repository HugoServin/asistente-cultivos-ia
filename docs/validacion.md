# Validación local inicial

**Registro histórico de validación inicial.** Los resultados de la actualización se encuentran en [mejoras_diciembre.md](mejoras_diciembre.md); la validación pública está en [validacion_publica.md](validacion_publica.md).

Se aprobaron 16 pruebas de API y una prueba básica de interfaz con Streamlit AppTest. La API empleó el SVM real y un doble visual para aislar reglas. Se comprobaron entradas inválidas, autorización, sesión inexistente, aislamiento entre dos sesiones, revisión/corrección de identificación, confirmación y descarte visual, archivo corrupto, tamaño máximo y exportación.

Además, se reejecutaron 21 escenarios originales, 30 pruebas sistemáticas y 30 de rangos, todos aprobados. Los relojes controlados y los datos sintéticos de estas pruebas no representan sesiones reales de usuarios.

El recorrido separado con ResNet50 real cargó los pesos verificados, clasificó una imagen de demostración ya utilizada anteriormente, confirmó la asociación y exportó el respaldo. Los tiempos específicos están en prueba_modelo_real.json y no son un benchmark; se midió una sola petición en CPU.

Quedan pendientes la inspección visual manual, recorridos completos en navegador, concurrencia, reinicio/recuperación, medición de tareas con usuarios y prueba desde URL pública. No se presenta una nueva accuracy a partir de estas comprobaciones.

Durante la primera corrida se corrigió una fecha de prueba que resultaba futura en la zona horaria del servidor. La aplicación mantuvo correctamente la validación de fechas. La suite final usa fecha pasada fija.
