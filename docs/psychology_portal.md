# psychology_portal

## Problema
Que el paciente, o su tutor, reserve citas, firme documentos y consulte sus
citas y recibos sin llamar al consultorio.

## Cómo funciona en Odoo
- El portal es un conjunto de rutas HTTP y plantillas; `portal.signature_form`
  ya resuelve la firma.
- Las facturas ya se ven en `/my/invoices`.
- Las horas hábiles salen de `resource.calendar`.

## Decisiones
- Reprogramar: el enlace del correo lleva a `/my/psychology/reschedule/<id>`, que
  solo abre quien actúa por el paciente. Lo ofrecido es siempre lo libre ahora
  (las opciones guardadas que siguen libres más las 5 más cercanas hoy), y la
  reserva usa `_portal_book` con la propuesta: acepta esas horas aunque tengan
  menos de 24 horas de aviso, y la propuesta se toma una sola vez.
- Los usuarios del portal no tienen permisos sobre los modelos: cada ruta busca
  con `sudo()` a partir de `_portal_patients`, que decide por quién actúa cada
  contacto.
- Un adulto actúa por sí mismo; un menor, por medio de sus tutores. Al cumplir
  18 años el tutor deja de ver sus datos.
- La página de reserva muestra la agenda completa del terapeuta del paciente:
  horas libres en verde y ocupadas en gris. `_portal_schedule` devuelve solo
  (hora, libre): de una hora ocupada el portal no recibe paciente, motivo ni
  consultorio, así que no hay forma de que se filtren en la plantilla.
- Al reservar se avisa a recepción y al terapeuta con `message_notify` (bandeja o
  correo según cada usuario), sin colgarlo de la cita para no abrir su chatter.
  Si el aviso falla se registra y la reserva se conserva.
- La reserva queda como «Programada» para que el consultorio la confirme.
- La firma desde el portal queda registrada por el usuario del portal.
- No se instala el módulo de sitio web: con `portal` basta.
- El paciente nunca se registra solo ni elige terapeuta: recepción lo da de alta
  y lo invita desde su ficha con el asistente de acceso de `portal` (al tutor si
  es menor). El registro abierto queda fijado en «solo por invitación».

## Aprendizajes
Si un controlador atrapa un error de validación, la operación debe ir dentro de
un `savepoint`, o lo que alcanzó a guardarse se queda.

## Cómo probar
    odoo-bin -d pruebas -i psychology_portal --test-enable --test-tags /psychology_portal --stop-after-init

En pantalla: dar acceso de portal a un paciente inventado, entrar con ese
usuario, reservar y firmar.

## Pendientes
- Cancelar y reprogramar desde el portal.
- Horario por terapeuta y sus ausencias.
- Aviso al reservar.
