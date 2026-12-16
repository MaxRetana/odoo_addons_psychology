# psychology_consent

## Problema
Los datos de salud exigen consentimiento expreso y por escrito, también del
tutor cuando el paciente es menor.

## Cómo funciona en Odoo
- El widget `signature` guarda la firma como imagen en un `Binary`.
- Un campo calculado y almacenado copia el texto de la plantilla.

## Decisiones
- El texto se copia al consentimiento y la plantilla usada no se puede editar:
  lo firmado no cambia.
- Solo se firma con plantillas marcadas como revisadas legalmente.
- Firmado no se edita ni se borra; sí se puede revocar, con motivo.
- Falta de consentimiento avisa en la ficha, no bloquea la agenda.

## Cómo probar
    odoo-bin -d pruebas -i psychology_consent --test-enable --test-tags /psychology_consent --stop-after-init

## Pendientes
- Revisión de los textos por un abogado (LFPDPPP).
- La firma es una imagen, no una firma electrónica certificada.
- Revisar en pantalla la captura de firma y el PDF.
- Definir qué pasa cuando el menor cumple 18.
