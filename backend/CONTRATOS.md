# Contratos de la API de TRAMA

Este documento describe los contratos de la versión entregada del backend: autenticación, perfil de pacientes, seguimiento, informes y asistencia mediante IA. Los esquemas de entrada y respuesta se definen en `app/schemas/` y las rutas en `app/api/`. La documentación interactiva de FastAPI está disponible en `/docs` y el esquema OpenAPI en `/openapi.json`.

En las rutas siguientes, `P` representa `/api/pacientes/{paciente_id}` y `S` representa `P/sesiones/{sesion_id}`. Los identificadores de la ruta corresponden a registros del contexto autorizado.

## 1. Autenticación y acceso

| Método y ruta | Entrada | Respuesta satisfactoria |
| --- | --- | --- |
| `GET /api/salud` | — | `200`, `{"estado":"ok","postgresql":"conectado"}` |
| `POST /api/auth/registro` | `nombre`, `apellido`, `email`, `password` | `201`, profesional registrado |
| `POST /api/auth/login` | `email`, `password` | `200`, profesional autenticado y cookie `sesion` |
| `GET /api/auth/me` | Cookie de sesión | `200`, profesional autenticado |
| `POST /api/auth/logout` | Cookie de sesión | `204`, revocación de la sesión y eliminación de la cookie |

La respuesta pública del profesional incluye `id`, `nombre`, `apellido`, `email` y `activo`; no incluye contraseñas ni hashes. El registro exige una contraseña de al menos ocho caracteres. El correo se normaliza y un conflicto de registro devuelve `409`. Las credenciales inválidas devuelven `401`.

La autenticación utiliza un token opaco aleatorio, no JWT. Su vigencia es de ocho horas desde el inicio de sesión. La cookie es `HttpOnly`, `SameSite=Lax`, con `Secure` según la configuración de producción. Se almacena el hash del token en PostgreSQL y las contraseñas se protegen mediante Argon2.

Todas las operaciones de pacientes y seguimiento requieren una sesión válida y una cuenta activa. El backend verifica la pertenencia del paciente al profesional y la de los registros secundarios a su contexto. No hay acceso compartido entre cuentas. Las operaciones de escritura con encabezado `Origin` se rechazan si este no coincide con el origen de la API ni con los orígenes permitidos.

## 2. Convenciones comunes

- Los cuerpos JSON utilizan `snake_case`; las fechas de dominio usan `YYYY-MM-DD`.
- Los IDs y propietarios se asignan en el servidor. Los cuerpos no permiten reasignar el paciente, el profesional ni la sesión de origen. El registro unificado admite IDs de observaciones existentes para identificarlas durante una edición.
- Las ediciones parciales validan el registro resultante: un campo omitido conserva su valor; `null` solo se admite donde el esquema lo permite. Un PATCH individual vacío no modifica datos. El PATCH de sesión completa utiliza un contrato específico, descrito en la sección 5.
- El texto obligatorio se recorta y no puede quedar vacío. El texto opcional vacío o compuesto por espacios se normaliza a `null`; las fechas opcionales vacías también se normalizan a `null`.
- Los PUT de admisión y de compatibilidad reemplazan los campos del registro; los opcionales omitidos vuelven a sus valores por defecto.

### Paginación

Las listas de dominio reciben `offset=0` y `limit=20` por defecto. Se admite `offset >= 0` y `1 <= limit <= 100`. La respuesta tiene el formato:

```json
{"items": [], "total": 0, "offset": 0, "limit": 20}
```

`total` cuenta los resultados autorizados que cumplen los filtros antes de paginar. Si el desplazamiento excede la cantidad de resultados, `items` queda vacío y se conserva `total`.

### Errores

| Estado | Significado |
| --- | --- |
| `401` | Credenciales inválidas o sesión ausente, vencida, revocada o asociada a una cuenta inactiva. |
| `403` | Origen HTTP no permitido en una operación de escritura. |
| `404` | Recurso inexistente, ajeno al profesional o fuera del contexto de la ruta. |
| `409` | Conflicto de integridad o registro de cuenta no disponible. |
| `422` | Entrada inválida, incumplimiento de validaciones o falta de sesiones en el período solicitado para generar un informe. |
| `503` | Base de datos no disponible o integración externa no configurada/no disponible. |
| `500` | Error interno de base de datos no contemplado por los casos anteriores. |

Las respuestas de error de dominio contienen `detail`. Los errores de validación de esquemas contienen una lista de detalles; la ruta de salud tiene una respuesta específica para la indisponibilidad de PostgreSQL. No se exponen detalles SQL ni respuestas privadas de proveedores externos.

## 3. Pacientes y perfil

| Recurso | Métodos y rutas | Respuesta satisfactoria |
| --- | --- | --- |
| Pacientes | `GET /api/pacientes` | `200`, página de pacientes |
| Alta de paciente | `POST /api/pacientes` | `201`, paciente |
| Paciente individual | `GET P`, `PATCH P` | `200`, paciente |
| Admisión | `GET P/admision`, `PUT P/admision` | `200`; PUT devuelve `201` al crear |
| Escolaridades | `GET P/escolaridades`, `POST P/escolaridades` | `200`, página; `201`, escolaridad creada |
| Escolaridad individual | `GET`, `PATCH`, `PUT P/escolaridades/{escolaridad_id}` | `200`, escolaridad |
| Profesionales intervinientes | `GET P/profesionales-tratantes`, `POST P/profesionales-tratantes` | `200`, página; `201`, contacto creado |
| Profesional interviniente individual | `GET`, `PATCH`, `PUT P/profesionales-tratantes/{profesional_tratante_id}` | `200`, contacto |

Los PUT individuales de escolaridades y profesionales intervinientes se mantienen por compatibilidad y están deprecados en OpenAPI. Para ediciones parciales se utiliza PATCH.

### Datos y reglas

- **Paciente:** al crear se requieren `nombre`, `apellido`, `fecha_nacimiento` y `fecha_inicio_seguimiento`. El seguimiento no puede comenzar antes del nacimiento. `activo` puede modificarse mediante PATCH; desactivar no elimina ni bloquea la consulta de su historial por el propietario. La lista incluye pacientes activos e inactivos, ordenados por apellido, nombre e ID ascendentes.
- **Admisión:** requiere `fecha` y `motivo_consulta`. Son opcionales `antecedentes_personales`, `antecedentes_evolutivos`, `antecedentes_salud`, `grupo_familiar`, `tratamientos_actuales` y `observaciones`. Existe una única admisión por paciente. Si todavía no existe, GET devuelve `404`; PUT crea o reemplaza. Una restricción de unicidad protege contra altas concurrentes duplicadas.
- **Escolaridad:** requiere `institucion`, `nivel`, `grado_anio_sala`, `modalidad` y `fecha_inicio`. Admite `jornada`, `fecha_fin`, `apoyos`, `observaciones`, `referente_nombre`, `referente_rol` y `referente_contacto` opcionales.
- **Profesional interviniente:** requiere `nombre`, `especialidad` y `fecha_inicio`; admite `contacto`, `fecha_fin` y `observaciones` opcionales. Estos registros son contactos, no cuentas con permisos de acceso.

En escolaridades y contactos, el final del período no puede ser anterior al inicio. Se admiten varias escolaridades vigentes. Ambas listas se ordenan por fecha de inicio e ID descendentes.

## 4. Objetivos, sesiones y observaciones individuales

| Recurso | Métodos y rutas | Respuesta satisfactoria |
| --- | --- | --- |
| Objetivos | `GET P/objetivos`, `POST P/objetivos` | `200`, página; `201`, objetivo creado |
| Objetivo individual | `GET`, `PATCH`, `PUT P/objetivos/{objetivo_id}` | `200`, objetivo |
| Evidencias de objetivo | `GET P/objetivos/{objetivo_id}/observaciones` | `200`, página de evidencias |
| Sesiones | `GET P/sesiones`, `POST P/sesiones` | `200`, página; `201`, sesión creada |
| Sesión individual | `GET S`, `PATCH S` | `200`, sesión |
| Observaciones | `GET S/observaciones`, `POST S/observaciones` | `200`, página; `201`, observación creada |
| Observación individual | `GET`, `PATCH S/observaciones/{observacion_id}` | `200`, observación |

El PUT individual de objetivos está deprecado en OpenAPI.

### Objetivos

Campos: `descripcion`, `fecha_inicio`, `estado` (por defecto `activo`), `fecha_cierre` y `observaciones_generales` (opcionales). La descripción y la fecha de inicio son obligatorias al crear.

- `activo`: no admite fecha de cierre.
- `cumplido` y `cerrado`: requieren fecha de cierre igual o posterior al inicio. Cerrar un objetivo no equivale a cumplirlo.
- Para reabrir un objetivo se envía `estado: "activo"` y `fecha_cierre: null` en la misma edición.

La lista se ordena por fecha de inicio e ID descendentes. Las evidencias se recuperan de las observaciones vinculadas al objetivo y añaden `fecha_sesion`; se ordenan por fecha de sesión e ID de observación descendentes. No se duplican registros para construir esta vista.

### Sesiones y observaciones

Una sesión requiere `fecha` y `presente` (booleano estricto); `nota_general` es opcional. Se admiten ausencias y sesiones sin observaciones. La lista ordena por fecha e ID descendentes.

Una observación admite `objetivo_id`, `contexto`, `conducta_observable`, `intervencion`, `resultado` y `nota_libre`. Al menos uno de los cinco campos de contenido debe tener texto. El objetivo es opcional y, si se indica, debe pertenecer al mismo paciente. `objetivo_id: null` elimina el vínculo, no el objetivo. Las observaciones se ordenan por ID ascendente.

No existen endpoints DELETE individuales de sesiones u observaciones. La eliminación explícita de observaciones se realiza mediante el contrato de edición unificada.

## 5. Registro unificado de sesiones

| Método y ruta | Resultado |
| --- | --- |
| `POST P/sesiones/completa` | `201`, sesión creada junto con sus observaciones |
| `PATCH S/completa` | `200`, sesión editada junto con sus observaciones |

Ambas rutas reciben `fecha`, `presente`, `nota_general` (opcional), `observaciones` y `observaciones_eliminar`. Las dos listas son opcionales, vacías por defecto, con un máximo de 30 elementos cada una. La fecha y la asistencia son obligatorias también en el PATCH unificado.

Ejemplo de alta (el ID de objetivo debe corresponder al paciente):

```json
{
  "fecha": "2026-12-13",
  "presente": true,
  "nota_general": "Registro de ejemplo.",
  "observaciones": [
    {
      "objetivo_id": 5,
      "contexto": "Actividad de lectura",
      "conducta_observable": "Solicitó ayuda para resolver la consigna"
    }
  ]
}
```

La respuesta contiene `sesion` (objeto `SesionRespuesta`) y `observaciones` (lista completa de `ObservacionRespuesta`, ordenada por ID).

En la edición, una observación sin `id` crea un nuevo registro; una con `id` actualiza sus campos completos. Las observaciones existentes omitidas se conservan. Para eliminar una observación se incluye su ID en `observaciones_eliminar`. No se admiten IDs repetidos ni actualizar y eliminar el mismo ID. En el alta no se admiten IDs de observaciones existentes ni eliminaciones.

Se comprueba que los IDs de observación pertenezcan a la sesión editada y que los objetivos correspondan al paciente. La sesión y sus observaciones se escriben en una única transacción: un fallo anterior al commit revierte todos los cambios.

## 6. Cronología

`GET P/cronologia` devuelve `200` y una `Pagina[EntradaCronologia]`. Cada elemento contiene `id`, `paciente_id`, `fecha`, `presente`, `nota_general` y la lista completa de `observaciones` de esa sesión, ordenada por ID ascendente.

Admite los parámetros `desde` y `hasta` como fechas opcionales inclusivas, además de `offset` y `limit`. Un intervalo invertido devuelve `422`. Se pagina por sesión (no por observación), con orden fecha/ID descendente. Incluye ausencias y sesiones sin observaciones.

La cronología es una consulta sobre las fuentes existentes: no crea tablas ni registros independientes y no posee operaciones de escritura.

## 7. Informes

| Método y ruta | Resultado |
| --- | --- |
| `GET P/informes` | `200`, página de informes, orden fecha/ID descendente |
| `POST P/informes` | `201`, informe guardado como borrador |
| `GET P/informes/{informe_id}` | `200`, informe individual |
| `PATCH P/informes/{informe_id}` | `200`, informe actualizado |
| `POST P/informes/generar` | `200`, borrador temporal asistido por IA (ver sección 8) |

Para guardar un informe se requieren `titulo`, `periodo_desde`, `periodo_hasta` y `contenido`. `fecha` utiliza por defecto la fecha local del servidor; `estado` es `borrador` al crear y `asistido_ia` es un booleano estricto, por defecto `false`. El período es inclusivo y admite un solo día. No se permite que el final sea anterior al inicio.

```json
{
  "titulo": "Seguimiento de noviembre",
  "periodo_desde": "2026-11-01",
  "periodo_hasta": "2026-11-30",
  "contenido": "Texto de ejemplo revisado por el profesional.",
  "asistido_ia": false
}
```

La respuesta incluye los campos anteriores, `id`, `paciente_id`, `fecha` y `estado`. El PATCH permite modificar título, período, fecha, contenido, estado y marca de asistencia; ningún campo admite `null`. Finalizar requiere `{"estado":"finalizado"}` explícito. Un informe finalizado sigue siendo editable y puede volver a borrador. No hay firma, bloqueo irreversible ni actualización de las fuentes del seguimiento. No existe DELETE de informes.

## 8. Integraciones de inteligencia artificial

TRAMA integra Groq para transcripción y generación de texto. La clave se configura mediante variables de entorno. El modelo de texto predeterminado es `openai/gpt-oss-20b` y puede configurarse. Las operaciones asistidas no guardan automáticamente contenido ni modifican objetivos; requieren revisión del profesional y una operación de guardado independiente.

Si falta la configuración, la API devuelve `503` con `{"detail":"Servicio externo no configurado"}`. Una falla del proveedor o una respuesta inválida devuelve `503` con `{"detail":"Servicio externo no disponible"}`. El registro manual y las consultas de seguimiento no dependen de estas integraciones.

### 8.1. Transcripción temporal

`POST /api/transcripciones` requiere sesión válida. Recibe `multipart/form-data` con un archivo en el campo `audio` y devuelve:

```json
{"texto": "Transcripción editable."}
```

Se utiliza `whisper-large-v3-turbo` en español. El adaptador admite las extensiones `webm`, `wav`, `mp3`, `m4a`, `mp4`, `ogg`, `flac`, `mpeg` y `mpga`, con un límite de 25 MiB (25 × 1024 × 1024 bytes). La ausencia del archivo o un archivo vacío con proveedor configurado devuelve `422`; extensión no admitida o tamaño excesivo detectado por el adaptador se traduce en `503`.

El audio se procesa temporalmente y se cierra incluso ante errores. No se almacena permanentemente en TRAMA. La transcripción devuelta no se guarda hasta que el profesional la confirme mediante las operaciones de registro correspondientes.

### 8.2. Organización de una observación

`POST P/observaciones/organizar` recibe `{"texto":"Relato de la sesión"}`. El texto debe contener entre 5 y 12.000 caracteres, con al menos cinco después de recortar espacios.

Devuelve una propuesta con los campos `contexto`, `conducta_observable`, `intervencion`, `resultado` y `nota_libre`, cada uno con texto de hasta 3.500 caracteres o `null`. Al menos un campo debe contener información. El resultado no se persiste ni incluye una asociación automática a un objetivo.

### 8.3. Organización de un registro completo

`POST P/observaciones/organizar-registro` recibe el mismo cuerpo de texto que la operación anterior. El backend recupera los IDs y descripciones de los objetivos del paciente y los proporciona al modelo junto con el relato.

Ejemplo de respuesta:

```json
{
  "nota_general": "Se trabajó sobre comprensión de consignas.",
  "observaciones": [
    {
      "objetivo_id": 5,
      "contexto": "Actividad de lectura",
      "conducta_observable": "Solicitó ayuda",
      "intervencion": null,
      "resultado": null,
      "nota_libre": null
    }
  ]
}
```

La respuesta admite hasta seis observaciones y debe contener una nota general o al menos una observación. Pydantic valida la estructura y el adaptador sustituye por `null` cualquier asociación a un objetivo no incluido entre los permitidos. La IA no crea objetivos ni decide su cumplimiento. El profesional puede editar o descartar las propuestas antes de guardar mediante el registro unificado.

### 8.4. Generación de un borrador de informe

`POST P/informes/generar` recibe:

```json
{
  "titulo": "Seguimiento de noviembre",
  "periodo_desde": "2026-11-01",
  "periodo_hasta": "2026-11-30"
}
```

La API verifica el acceso al paciente y recupera todas las sesiones del período inclusivo, sus observaciones y los objetivos vinculados, sin limitarse a la página visible. Incluye ausencias y sesiones sin observaciones. Si el generador está configurado pero no existen sesiones en el intervalo, devuelve `422` sin llamar al proveedor.

El adaptador de Groq envía el título, período y datos necesarios del seguimiento, sin incluir los campos identificatorios de la ficha del paciente. Los textos libres pueden contener información identificatoria introducida por el profesional. El estado de cada objetivo al cierre del período se calcula a partir de sus fechas registradas, sin un historial de versiones.

El generador instruye al modelo para redactar a partir de las fuentes y no inventar información ni formular diagnósticos. Se rechazan contextos excesivos y respuestas vacías, excesivas o marcadas como truncadas por el proveedor.

La respuesta es un borrador editable en Markdown, compatible con `InformeCrear`, sin `id` ni `paciente_id`:

```json
{
  "titulo": "Seguimiento de noviembre",
  "fecha": "2026-12-01",
  "periodo_desde": "2026-11-01",
  "periodo_hasta": "2026-11-30",
  "contenido": "Borrador para revisión profesional.",
  "estado": "borrador",
  "asistido_ia": true
}
```

La fecha corresponde a la fecha local del servidor al generar. El borrador no se inserta en PostgreSQL; después de revisarlo, se guarda mediante `POST P/informes`. Finalizar es una acción independiente.

## 9. Verificación de los contratos

Las pruebas del directorio `tests/` cubren autenticación, aislamiento entre cuentas, paginación, integridad del perfil, objetivos y evidencias, seguimiento, cronología, registro unificado, informes y fallas de integraciones. El runner `tests/run_postgres_tests.py` utiliza una instancia temporal de PostgreSQL independiente de las bases de desarrollo y producción.

Las instrucciones de ejecución se encuentran en [README.md](README.md). Los esquemas exactos y las rutas pueden consultarse en OpenAPI y en los archivos `app/schemas/`, `app/api/`, `app/services/` y `app/integrations/`.
