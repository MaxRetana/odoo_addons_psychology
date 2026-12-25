# psychology_appointment

## Problema
Agendar citas por terapeuta y consultorio, sin empalmes, registrando
cancelaciones e inasistencias, sin revelar quién es paciente.

## Cómo funciona en Odoo
- Todo usuario interno puede leer `calendar.event`. Marcarlo como privado se lo
  ocultaría también a recepción.
- El calendario ofrece recurrencia sobre eventos, no sobre otros modelos.

## Decisiones
- La tolerancia de cancelación es un campo de `res.company` (horas, 24 por
  defecto, no negativa). `late_cancel` se calcula al cancelar y no depende del
  ajuste: cambiarlo después no reescribe cancelaciones pasadas.
- `psychology.appointment` es un modelo propio y guarda los datos del paciente.
  Cada cita tiene un evento enlazado llamado "Cita" que solo marca ocupado al
  terapeuta; no se puede modificar desde Calendario.
- La repetición crea citas reales (cada una con su estado) y suma semanas en la
  hora local para que no se mueva con el horario de verano.
- Un terapeuta suplente ve el nombre del paciente en su agenda, pero no su ficha.

## Cómo probar
    odoo-bin -d pruebas -i psychology_appointment --test-enable --test-tags /psychology_appointment --stop-after-init

## Pendientes
- Revisión visual de la interfaz y captura de pantalla.
- No se puede reprogramar una serie completa.
