# psychology_reminder

## Problema
Recordar las citas para reducir inasistencias, sin que el mensaje revele datos
clínicos ni llegue a quien no lo autorizó.

## Cómo funciona en Odoo
- Community no incluye WhatsApp (es de Enterprise), así que se llama directo a la
  API de WhatsApp Cloud de Meta.
- El correo usa una plantilla (`mail.template`) editable desde Ajustes técnicos.
- Una acción planificada corre cada hora. Cada envío se confirma en la base con
  `ir.cron._commit_progress`, porque un mensaje enviado no se puede deshacer.

## Decisiones
- Autorización por canal y apagada por defecto: el recordatorio revela que la
  persona acude a un consultorio.
- El mensaje no lleva el nombre del paciente: solo fecha, hora y consultorio.
- A un menor se le recuerda a través de su primer tutor.
- Si se reprograma la cita, se vuelve a recordar. Un envío fallido se reintenta.
- El token de WhatsApp solo lo ve el administrador del sistema.

## Cómo probar
    odoo-bin -d pruebas -i psychology_reminder --test-enable --test-tags /psychology_reminder --stop-after-init

En pantalla: autorizar el correo en un paciente, agendar una cita dentro de las
próximas 24 horas y usar "Enviar recordatorio".

## Configurar WhatsApp
1. Crear una app de WhatsApp Business en Meta y obtener el ID del número y un
   token permanente.
2. Aprobar una plantilla con tres parámetros: fecha, hora y consultorio.
3. Capturarlo en Ajustes > Psicología.

## Pendientes
- Probar WhatsApp con una cuenta real (solo está probado con una API simulada).
- Probar la entrega de correo con un servidor saliente real.
- Confirmación de entrega y respuesta del paciente.
- El nombre del consultorio puede revelar el tipo de servicio.
