# Modelo de datos: Núcleo de consultas jurídicas con IA

## Alcance de persistencia

Los registros representan contexto temporal, no historial de cuentas. Solo se admiten consultas
generales que no contengan información personal ni contenido jurídico sensible o confidencial.
El uso de Gemini en nivel gratuito puede permitir que Google use el contenido para mejorar sus
productos. No utilizar datos reales de personas o instituciones.

## Entidades

### Conversation

Representa el contexto aislado de un caso durante una conversación activa.

| Campo | Tipo lógico | Reglas |
|---|---|---|
| `id` | UUID | Obligatorio, único, generado por el servidor; se entrega al cliente para seguimientos. |
| `session_key` | Cadena | Obligatorio; identifica la sesión anónima propietaria. No es un usuario ni una cuenta. No debe registrarse en logs. |
| `created_at` | Fecha y hora | Obligatorio; se establece al crear la conversación. |
| `updated_at` | Fecha y hora | Obligatorio; se actualiza al guardar un turno exitoso. |
| `expires_at` | Fecha y hora | Obligatorio; se fija según `CONVERSATION_TTL_MINUTES` y se renueva tras cada turno exitoso. |

### Message

Representa una consulta o una respuesta, ordenada dentro de una conversación.

| Campo | Tipo lógico | Reglas |
|---|---|---|
| `id` | Entero generado | Obligatorio, único. |
| `conversation_id` | UUID / relación | Obligatorio; referencia una `Conversation`. Al borrar la conversación se borran sus mensajes. |
| `sequence` | Entero positivo | Obligatorio; determina el orden y es único dentro de la conversación. |
| `role` | Enumeración | Obligatorio; valores permitidos: `user`, `assistant`. |
| `content` | Texto | Obligatorio y no vacío; texto de la consulta o respuesta. No se define límite de longitud nuevo en esta fase. |
| `created_at` | Fecha y hora | Obligatorio; se establece al persistir el turno. |

## Relaciones e invariantes

- Una `Conversation` tiene cero o más `Message`; cada `Message` pertenece a exactamente una
  conversación.
- Cada solicitud de seguimiento debe coincidir con `Conversation.id` y con la sesión anónima
  actual. Un ID inexistente, vencido o perteneciente a otra sesión no permite acceso.
- El contexto se reconstruye únicamente con los mensajes de esa conversación, por `sequence`
  ascendente, y se envía al proveedor junto con la nueva consulta.
- Una solicitud vacía no crea registros ni invoca Gemini.
- La pareja de mensajes `user` y `assistant` se guarda solo tras una respuesta utilizable. Si
  Gemini falla o vence el timeout, no se modifica el contexto guardado y el cliente conserva
  la consulta para reintentar.
- La fecha de expiración se renueva solo después de una respuesta exitosa. Al vencer, la
  conversación deja de estar disponible y sus mensajes se eliminan mediante limpieza de
  registros expirados.
- No se crea entidad de usuario, institución, plan, pago ni expediente en esta funcionalidad.

## Ciclo de vida

`Activa` → `Expirada` al superar `CONVERSATION_TTL_MINUTES` sin actividad exitosa → eliminada
por la rutina de limpieza. Recargar la página inicia una conversación nueva; no se restaura un
historial persistente.
