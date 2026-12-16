# psychology_assessment

## Problema
Aplicar y calificar escalas psicológicas dentro del expediente, sin incluir
instrumentos sin permiso y sin que otros vean los resultados.

## Cómo funciona en Odoo
- La app Encuestas deja ver las respuestas a cualquier usuario de Encuestas.
- El mixin de auditoría de `psychology_clinical_record` ya registra accesos e
  impide borrar; se reutiliza.

## Decisiones
- Modelos propios en lugar de Encuestas (la tarjeta proponía Encuestas), para
  que solo el terapeuta asignado lea los resultados.
- No se incluye ningún instrumento. Cada escala exige anotar la licencia o el
  permiso y confirmarlo antes de aplicarla.
- Una escala usada no se modifica: cambiaría el significado de resultados
  anteriores.
- En la bitácora queda una lectura por evaluación, no una por respuesta.

## Cómo probar
    odoo-bin -d pruebas -i psychology_assessment --test-enable --test-tags /psychology_assessment --stop-after-init

En pantalla: como administrador crear una escala inventada; como terapeuta
aplicarla a un paciente propio y terminarla.

## Pendientes
- Subescalas, ponderaciones y normas.
- Que el paciente conteste en línea (dependería del portal).
- Gráfica de evolución y reporte PDF.
