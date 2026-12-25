# psychology_base

## Problema
Un consultorio necesita registrar pacientes, sus tutores y su terapeuta, sin que
cada terapeuta vea a los pacientes de los demás.

## Cómo funciona en Odoo
- `psychology.patient` delega en `res.partner` (`_inherits`): el paciente es un
  contacto, así que se podrá facturar y agendar con las apps nativas.
- Permisos: ACL por grupo más reglas de registro. Las reglas de grupo se suman
  (OR), por eso el administrador, que hereda Recepción, ve a todos.

## Decisiones
- Modelo propio en vez de campos en `res.partner`: las reglas sobre contactos
  dejarían ver pacientes a usuarios sin rol de psicología.
- Terapeuta no hereda Recepción y solo tiene lectura, salvo que puede dar de alta
  pacientes: se le asignan a él y no puede dárselos a otro. Como no puede crear
  contactos, el alta se hace con permisos elevados tras validar esa regla.
- El terapeuta es obligatorio (restricción en modelo y vista). Los pacientes
  anteriores sin terapeuta se listan con el filtro «Sin terapeuta».

## Cómo probar
    odoo-bin -d pruebas -i psychology_base --test-enable --test-tags /psychology_base --stop-after-init

## Pendientes
- Los datos de contacto del paciente siguen visibles en la app Contactos.
- Mayoría de edad fija en 18.
- Captura de pantalla y revisión visual de la interfaz.
- Para la OCA: probar actualización y generar el README con sus herramientas.
