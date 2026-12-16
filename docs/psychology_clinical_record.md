# psychology_clinical_record

## Problema
Guardar el expediente clínico de forma que solo lo lea el terapeuta asignado,
sin borrados y con rastro de quién lo vio o cambió.

## Cómo funciona en Odoo
- Las reglas de registro limitan por terapeuta del paciente; un usuario con
  varios roles no gana acceso clínico por ser recepción.
- Un `Binary(attachment=True)` hereda los permisos de su registro.
- `_fetch_query` es el punto común de lectura (formulario, búsqueda, exportación).

## Decisiones
- Sin chatter: nada clínico llega a mensajes, correos ni recordatorios.
- El administrador no lee contenido clínico salvo de sus propios pacientes.
- Los campos clínicos no se precargan: listar no cuenta como lectura.
- La bitácora guarda nombres de campos, nunca valores.
- Firma: estado bloqueado con autor y fecha; las correcciones son notas nuevas.

## Cómo probar
    odoo-bin -d pruebas -i psychology_clinical_record --test-enable --test-tags /psychology_clinical_record --stop-after-init

## Pendientes
- Validación legal (NOM-004, NOM-024, LFPDPPP) antes de usar datos reales.
- Sin firma electrónica, cifrado en reposo ni política de conservación.
- Historia y plan editables sin versiones anteriores.
- Revisión visual de la interfaz.
