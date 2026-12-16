# TRAMA — Sistema de seguimiento psicopedagógico

Trabajo Final Integrador de la Tecnicatura Universitaria en Programación a Distancia — Universidad Tecnológica Nacional (UTN).

**Grupo 157 · 2026**

- **Integrantes:** Alexia Rubin y María Victoria Volpe.
- **Tutor:** Sergio Andrés Antonini.

## Materiales de entrega

| Recurso | Enlace |
| --- | --- |
| Sistema publicado | [Acceder a TRAMA](https://trama-86wp.onrender.com) |
| Informe final | [Consultar informe en PDF](docs/TRAMA_Informe_Final_Grupo_157.pdf) |
| Video explicativo y demostración | [Ver presentación final](https://www.youtube.com/watch?v=kRajK-GhxH0) |

## Descripción del proyecto

TRAMA es una aplicación web orientada a psicopedagogos e integradores que realizan el seguimiento de niños y adolescentes.

El proyecto surge de las dificultades para documentar sesiones consecutivas, recuperar información dispersa y elaborar informes a partir de registros acumulados durante el tratamiento.

La aplicación centraliza el seguimiento de cada paciente y permite reutilizar las observaciones registradas durante las sesiones como evidencias de los objetivos de trabajo y como fuentes para la elaboración de informes.

Incorpora herramientas de transcripción de audio y asistencia mediante inteligencia artificial para reducir las tareas de documentación, manteniendo la revisión y validación del contenido bajo responsabilidad del profesional.

## Funcionalidades

- Registro y autenticación de profesionales con espacios de trabajo individuales.
- Gestión de pacientes, admisión, trayectoria escolar y profesionales intervinientes.
- Definición de objetivos terapéuticos, estados y consulta de evidencias vinculadas.
- Registro unificado de sesiones y observaciones.
- Grabación de audio, reproducción y transcripción editable.
- Organización asistida de registros mediante inteligencia artificial.
- Cronología del seguimiento con acceso a los registros de origen.
- Elaboración manual o asistida de informes por período.
- Edición, vista previa y gestión de informes en estado borrador o finalizado.
- Interfaz adaptable a dispositivos móviles y protección de cambios pendientes de guardado.

## Arquitectura y tecnologías

El sistema se organiza mediante un frontend React, una API REST desarrollada con FastAPI y una base de datos relacional PostgreSQL.

El backend utiliza una arquitectura de monolito modular, separando las rutas, validaciones, modelos de datos, reglas de negocio e integraciones externas.

| Componente | Tecnologías |
| --- | --- |
| Frontend | React, TypeScript, Vite, CSS |
| Backend | Python, FastAPI, Uvicorn |
| Modelado y validación | SQLModel, Pydantic |
| Base de datos | PostgreSQL, psycopg |
| Inteligencia artificial | Groq, Whisper, GPT-OSS |
| Seguridad | Argon2, sesiones revocables, cookies HttpOnly |
| Pruebas | Pytest, Node.js Test Runner, ESLint |
| Control de versiones y CI | Git, GitHub, GitHub Actions |
| Despliegue | Docker, Render, Neon |

### Decisiones técnicas relevantes

- Modelo relacional que permite consultar las observaciones desde las sesiones, las evidencias de los objetivos y la cronología, sin duplicar registros.
- Autenticación mediante sesiones revocables y autorización por pertenencia de los datos, verificadas en el backend.
- Guardado transaccional de sesiones y observaciones para evitar registros parciales.
- Generación de informes basada en las sesiones del período seleccionado y en el estado de los objetivos según sus fechas.
- Paginación, índices y reutilización de conexiones a PostgreSQL.
- Integraciones de IA independientes de las operaciones de persistencia, permitiendo continuar el registro manual cuando el proveedor externo no está disponible.
- Construcción Docker multietapa que reúne el frontend compilado y la API bajo un mismo origen.

## Organización del repositorio

```text
.
├── frontend/             # Interfaz web y pruebas del frontend
├── backend/
│   ├── app/              # API, modelos, servicios e integraciones
│   ├── scripts/          # Scripts auxiliares y datos de demostración
│   ├── tests/            # Pruebas unitarias y de integración
│   ├── init.sql          # Esquema de la base de datos
│   └── .env.example      # Configuración de ejemplo
├── docs/                 # Documentación y entregas académicas
├── scripts/              # Ejecución del entorno de desarrollo
├── .github/workflows/    # Verificaciones automatizadas
├── Dockerfile
└── README.md
```

## Instalación y ejecución local

### Requisitos

- Node.js 24 o superior y npm.
- Python 3.13.
- PostgreSQL 16 o superior, con las herramientas `psql` y `createdb`.
- Una clave de Groq para utilizar las funcionalidades asistidas por IA.

### Obtener el repositorio

```bash
git clone https://github.com/alx1as/tp_final_rubin_volpe.git
cd tp_final_rubin_volpe
```

### Instalar dependencias

Ejecutar los siguientes comandos desde la raíz del repositorio.

**Windows (PowerShell)**

```powershell
npm ci --prefix frontend
py -3.13 -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt

if (-not (Test-Path backend/.env)) {
    Copy-Item backend/.env.example backend/.env
}
```

**Linux / macOS**

```bash
npm ci --prefix frontend
python3.13 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt

if [ ! -f backend/.env ]; then
    cp backend/.env.example backend/.env
fi
```

### Configurar PostgreSQL

Crear la base e instalar el esquema una sola vez sobre una base vacía, utilizando un usuario de PostgreSQL con los permisos correspondientes.

```bash
createdb -h localhost -U USUARIO seguimiento
psql -h localhost -U USUARIO -d seguimiento -v ON_ERROR_STOP=1 -f backend/init.sql
```

En instalaciones existentes, conservar la base y aplicar únicamente las migraciones que correspondan. No volver a ejecutar el esquema inicial sobre una base en uso.

### Variables de entorno

Configurar el archivo `backend/.env` a partir de `backend/.env.example`.

```dotenv
DATABASE_URL=postgresql+psycopg://USUARIO:CONTRASEÑA@localhost:5432/seguimiento
ALLOWED_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
SESSION_COOKIE_SECURE=false

GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-20b
```

| Variable | Descripción |
| --- | --- |
| `DATABASE_URL` | Conexión a PostgreSQL. |
| `ALLOWED_ORIGINS` | Orígenes autorizados para las solicitudes. |
| `SESSION_COOKIE_SECURE` | Configuración de cookies para HTTP local o HTTPS en producción. |
| `GROQ_API_KEY` | Clave del proveedor de inteligencia artificial. |
| `GROQ_MODEL` | Modelo de generación de texto configurado. |

La clave de Groq puede obtenerse desde [Groq Console](https://console.groq.com/keys).

Sin esta clave, las funcionalidades manuales permanecen disponibles.

Las credenciales deben mantenerse fuera del repositorio. No publicar el archivo `.env`.

### Iniciar la aplicación

Desde la raíz del repositorio:

```bash
npm run dev
```

El comando inicia simultáneamente el frontend y el backend.

| Servicio | Dirección |
| --- | --- |
| Aplicación | http://localhost:5173 |
| API | http://127.0.0.1:8000 |
| Documentación Swagger | http://127.0.0.1:8000/docs |
| Estado de PostgreSQL | http://127.0.0.1:8000/api/salud |

Para detener ambos procesos, utilizar `Ctrl+C`.

## Despliegue en producción

TRAMA se encuentra publicado en:

**https://trama-86wp.onrender.com**

- **Render:** alojamiento del frontend compilado y la API mediante Docker.
- **Neon:** alojamiento de la base de datos PostgreSQL.
- **Groq:** servicios externos de transcripción y generación de texto.

El Dockerfile utiliza una construcción multietapa: Node.js compila el frontend y una segunda imagen basada en Python ejecuta FastAPI y sirve los archivos estáticos resultantes.

La configuración de producción se administra mediante variables de entorno, sin incorporar credenciales al código fuente.

### Reproducir el despliegue

1. Crear una base PostgreSQL e instalar el esquema correspondiente.
2. Configurar un servicio Docker desde la raíz del repositorio.
3. Definir `DATABASE_URL`, `ALLOWED_ORIGINS`, `SESSION_COOKIE_SECURE=true` y `GROQ_API_KEY`.
4. Configurar HTTPS y el puerto del contenedor mediante `PORT` (8000 por defecto).
5. Verificar la conexión a la base, la autenticación y las funcionalidades asistidas.

Para construir la imagen localmente:

```bash
docker build -t trama .
```

La construcción de la imagen no sustituye la configuración ni la inicialización de PostgreSQL.

## Pruebas y validación

El proyecto incluye pruebas automatizadas de frontend y backend, verificaciones de integración con PostgreSQL y recorridos de validación manual.

Resultados documentados en el informe final:

| Suite | Pruebas aprobadas | Fallos |
| --- | ---: | ---: |
| Frontend | 13 | 0 |
| Backend | 437 | 0 |

Las pruebas contemplan reglas críticas del sistema: aislamiento entre profesionales, validación de datos, transacciones, concurrencia, relaciones entre registros, generación de informes y protección de cambios pendientes.

### Frontend

```bash
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

### Backend

Activar el entorno virtual `backend/.venv` e instalar las dependencias de desarrollo:

```bash
python -m pip install -r backend/requirements-dev.txt
```

Ejecutar las pruebas unitarias:

```bash
python -m pytest -c backend/pytest.ini -m "not integration" -q
```

Para ejecutar la suite con PostgreSQL, configurar `POSTGRES_BIN` con la ubicación de los binarios de PostgreSQL.

En Linux / macOS:

```bash
export POSTGRES_BIN="$(pg_config --bindir)"
python backend/tests/run_postgres_tests.py
```

El runner crea una instancia temporal exclusiva para las pruebas, independiente de las bases de desarrollo y producción.

GitHub Actions ejecuta las verificaciones automatizadas ante cambios en el repositorio y pull requests.

Consultar [Validación y pruebas](docs/VALIDACION.md) para conocer los recorridos y criterios de comprobación.

## Documentación técnica y académica

### Entregas académicas

- [Propuesta y alcance del proyecto](PropuestadeProyecto.md)
- [Propuesta formal](docs/Propuesta_TPF_Volpe_Rubin.pdf)
- [Arquitectura de datos y diseño modular](docs/TFI_Unidad3_Volpe_Rubin_Arquitectura%20de%20datos%20y%20dise%C3%B1o%20modular.pdf)
- [Informe final](docs/TRAMA_Informe_Final_Grupo_157.pdf)

### Documentación técnica

- [Frontend](frontend/README.md)
- [Backend](backend/README.md)
- [Contratos de la API](backend/CONTRATOS.md)
- [Organización asistida por IA](docs/ORGANIZACION_IA.md)
- [Registro unificado de sesiones](docs/REGISTRO_UNIFICADO_IA.md)
- [Validación y pruebas](docs/VALIDACION.md)
- [Esquema de base de datos](backend/init.sql)

## Limitaciones y evolución futura

La versión actual está orientada al ejercicio profesional individual y no contempla el seguimiento compartido entre cuentas ni la administración de permisos institucionales.

Las funcionalidades de inteligencia artificial dependen de la disponibilidad del proveedor externo. No realizan diagnósticos ni sustituyen las decisiones profesionales.

Como posible evolución se plantea incorporar plantillas personalizables para sesiones e informes, adaptadas a las distintas metodologías y ámbitos de trabajo psicopedagógico.

Las pruebas y la demostración académica utilizan datos ficticios. Antes de incorporar información real, deberán evaluarse las condiciones de confidencialidad y tratamiento de datos sensibles, especialmente en las integraciones externas.

---

TRAMA · Grupo 157

Trabajo Final Integrador — Universidad Tecnológica Nacional · 2026
