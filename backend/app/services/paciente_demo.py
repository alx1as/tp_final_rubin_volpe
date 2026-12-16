"""Validación y carga del caso ficticio de Martina, sin confirmar la transacción."""

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models import (
    Admision, Escolaridad, Informe, Objetivo, Observacion, Paciente,
    Profesional, ProfesionalTratante, Sesion,
)
from app.schemas.admision import AdmisionGuardar
from app.schemas.escolaridad import EscolaridadGuardar
from app.schemas.informe import InformeDatos
from app.schemas.objetivo import ObjetivoGuardar
from app.schemas.observacion import ObservacionCrear
from app.schemas.paciente import PacienteCrear
from app.schemas.profesional_tratante import ProfesionalTratanteGuardar
from app.schemas.sesion import SesionCrear

ARCHIVO_JSON = Path(__file__).resolve().parents[2] / "scripts" / "paciente_demo.json"


def revisar_datos() -> dict[str, Any]:
    """Valida el caso con los esquemas reales de la API antes de escribir nada."""
    datos = json.loads(ARCHIVO_JSON.read_text(encoding="utf-8"))
    campos = {
        "paciente", "admision", "escolaridades", "profesionales_tratantes",
        "objetivos", "sesiones", "informes",
    }
    if set(datos) != campos:
        raise ValueError(f"Las secciones del JSON deben ser exactamente: {', '.join(sorted(campos))}")

    verificados: dict[str, Any] = {
        "paciente": PacienteCrear.model_validate(datos["paciente"]),
        "admision": AdmisionGuardar.model_validate(datos["admision"]),
        "escolaridades": [EscolaridadGuardar.model_validate(x) for x in datos["escolaridades"]],
        "profesionales_tratantes": [
            ProfesionalTratanteGuardar.model_validate(x)
            for x in datos["profesionales_tratantes"]
        ],
        "objetivos": [],
        "sesiones": [],
        "informes": [InformeDatos.model_validate(x) for x in datos["informes"]],
    }

    claves_objetivos: set[str] = set()
    for entrada in datos["objetivos"]:
        clave = entrada.get("clave")
        if not isinstance(clave, str) or not clave or clave in claves_objetivos:
            raise ValueError(f"Clave de objetivo duplicada o inválida: {clave!r}")
        claves_objetivos.add(clave)
        objetivo = ObjetivoGuardar.model_validate({k: v for k, v in entrada.items() if k != "clave"})
        verificados["objetivos"].append((clave, objetivo))

    for entrada in datos["sesiones"]:
        sesion = SesionCrear.model_validate({k: v for k, v in entrada.items() if k != "observaciones"})
        observaciones: list[tuple[str | None, ObservacionCrear]] = []
        for obs in entrada.get("observaciones", []):
            clave = obs.get("objetivo_clave")
            if clave is not None and clave not in claves_objetivos:
                raise ValueError(f"Una observación hace referencia a un objetivo inexistente: {clave!r}")
            validada = ObservacionCrear.model_validate({k: v for k, v in obs.items() if k != "objetivo_clave"})
            observaciones.append((clave, validada))
        if not sesion.presente and observaciones:
            raise ValueError(f"La sesión ausente del {sesion.fecha} no debe tener observaciones")
        verificados["sesiones"].append((sesion, observaciones))
    return verificados


def cargar(session: Session, datos: dict[str, Any], profesional: Profesional) -> int:
    p: BaseModel = datos["paciente"]
    existente = session.exec(
        select(Paciente).where(
            Paciente.profesional_id == profesional.id,
            Paciente.nombre == p.nombre,
            Paciente.apellido == p.apellido,
            Paciente.fecha_nacimiento == p.fecha_nacimiento,
        )
    ).first()
    if existente:
        raise ValueError(
            f"Martina Demo ya existe para esta cuenta (paciente ID {existente.id}). "
            "No se duplicaron ni modificaron registros."
        )

    paciente = Paciente(profesional_id=profesional.id, **p.model_dump())
    session.add(paciente)
    session.flush()

    session.add(Admision(paciente_id=paciente.id, **datos["admision"].model_dump()))
    for escolaridad in datos["escolaridades"]:
        session.add(Escolaridad(paciente_id=paciente.id, **escolaridad.model_dump()))
    for tratante in datos["profesionales_tratantes"]:
        session.add(ProfesionalTratante(paciente_id=paciente.id, **tratante.model_dump()))

    ids_objetivos: dict[str, int] = {}
    for clave, info in datos["objetivos"]:
        objetivo = Objetivo(paciente_id=paciente.id, **info.model_dump())
        session.add(objetivo)
        session.flush()
        ids_objetivos[clave] = objetivo.id

    for info, observaciones in datos["sesiones"]:
        sesion = Sesion(paciente_id=paciente.id, **info.model_dump())
        session.add(sesion)
        session.flush()
        for clave, info_obs in observaciones:
            session.add(Observacion(
                sesion_id=sesion.id,
                objetivo_id=ids_objetivos[clave] if clave else None,
                **info_obs.model_dump(exclude={"objetivo_id"}),
            ))

    for informe in datos["informes"]:
        session.add(Informe(paciente_id=paciente.id, **informe.model_dump()))
    session.flush()  # Detecta errores antes de hacer el único COMMIT.
    return paciente.id
