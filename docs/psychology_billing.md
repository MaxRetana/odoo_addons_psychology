# psychology_billing

## Problema
Cobrar sesiones sueltas y en paquete, registrar anticipos y cerrar el mes.

## Cómo funciona en Odoo
- Las facturas son `account.move`; los anticipos son pagos sin factura y el
  saldo sale de `credit - debit` del contacto.
- Los campos con `groups` no existen para los demás roles: así el terapeuta no
  ve importes aunque abra la cita.

## Decisiones
- La revisión del comprobante va en orden: recepción y después el terapeuta del
  paciente (los dos grupos ya existentes), y nadie aprueba los dos pasos. Cada
  paso deja una línea en `psychology.receipt.log`, que no se edita ni se borra.
  Los avisos son actividades de Odoo y un correo al paciente o a los tutores. Al
  subirlo, el archivo también se publica en el chatter del formulario como un
  adjunto aparte (`ir.attachment` ligado al comprobante, para que se vea su vista
  previa); el campo `file` sigue siendo la copia que valida y que se revisa. El
  adjunto sigue el acceso del comprobante: solo recepción y el terapeuta del
  paciente lo leen.
  Un comprobante revisado queda fijo: las correcciones son otro comprobante.
- El comprobante (`psychology.receipt`) cubre una o más citas con pago pendiente
  del mismo paciente. El archivo es un adjunto ligado al registro, así que hereda
  su acceso: solo recepción y el terapeuta del paciente lo leen. Se valida por
  los primeros bytes (JPG, PNG, PDF), no por el nombre, y pesa hasta 5 MB.
- El portal crea el comprobante con `sudo()` pero solo con las citas que el
  paciente debe; el paciente no recibe nunca el archivo de vuelta.
- Una inasistencia o cancelación tardía sin pagar (`penalty_pending`) bloquea que
  se agende al paciente. El bloqueo está en `create`, no en pantallas, así que
  alcanza a recepción, terapeuta, series y portal. Las citas ya agendadas no se
  tocan y una sesión cubierta por paquete no se adeuda. Se libera al pagar la
  factura, al perdonarla con motivo (`waive_reason`) o al autorizar un
  comprobante (`penalty_paid`).
- Cancelar pide quién cancela (`cancelled_by`): una cancelación del consultorio
  nunca es tardía.
- Sin CFDI por ahora (decidido el 2026-12-15).
- Se cobran sesiones realizadas, inasistencias y cancelaciones tardías; cada una
  se puede marcar como "No cobrar".
- Una factura borrador por pagador; la de un menor va al tutor.
- Recepción recibe el acceso de Facturación de Odoo.

## Cómo probar
    odoo-bin -d pruebas -i psychology_billing --test-enable --test-tags /psychology_billing --stop-after-init

## Pendientes
- Definir impuestos con el contador (los productos van sin impuesto).
- Los paquetes no vencen y no cubren sesiones anteriores a su creación.
- Revisión visual de la interfaz.
