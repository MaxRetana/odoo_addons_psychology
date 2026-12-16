# psychology_report

## Problema
Saber cuánto se ocupa el consultorio, cuánto se factura y cuántas citas se
pierden.

## Cómo funciona en Odoo
- Un reporte es un modelo con `_auto = False` cuya `_table_query` es una vista
  SQL; las vistas pivote y gráfica lo agrupan.
- Los ingresos ya están en el análisis de facturas (`account.invoice.report`).

## Decisiones
- El análisis de citas no tiene ningún dato del paciente.
- Los ingresos reutilizan el análisis de facturas, filtrado a sesiones y
  paquetes con factura publicada.
- La tasa de inasistencia se calcula solo sobre citas realizadas e
  inasistencias.
- Solo el administrador ve los reportes.

## Cómo probar
    odoo-bin -d pruebas -i psychology_report --test-enable --test-tags /psychology_report --stop-after-init

## Pendientes
- Ocupación en porcentaje: falta capturar las horas disponibles.
- Cobrado frente a facturado.
- Las traducciones de campos estándar (ID, nombre) las pone Odoo.
