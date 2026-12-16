#!/usr/bin/env python3
"""Carga un caso ficticio integral para probar el TFI. Uso exclusivo en la base de demostración de Neon.

Ejecutar desde backend/:
    .venv/bin/python scripts/cargar_paciente_demo_neon.py --validar
    .venv/bin/python scripts/cargar_paciente_demo_neon.py

No cambia código, no altera registros existentes y hace COMMIT una sola vez.
"""

import argparse
import json
import os
import sys
from pathlib import Path

# Permite importar 'app' incluso si se ejecuta el script desde otro directorio.
BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from pydantic import ValidationError
from sqlalchemy.engine import make_url
from sqlmodel import Session, select

from app.core.config import load_settings
from app.db.session import build_engine
from app.models import Profesional
from app.services.paciente_demo import cargar, revisar_datos


def elegir_profesional(session: Session, id_solicitado: int | None) -> Profesional:
    profesionales = session.exec(
        select(Profesional).where(Profesional.activo == True).order_by(Profesional.id)  # noqa: E712
    ).all()
    if not profesionales:
        raise ValueError("No hay profesionales activos. Primero registrate desde la aplicación.")

    print("\nCuentas profesionales activas:")
    for profesional in profesionales:
        print(f"  {profesional.id}: {profesional.nombre} {profesional.apellido} ({profesional.email})")
    if id_solicitado is None:
        if len(profesionales) == 1:
            elegido = profesionales[0]
        else:
            entrada = input("ID de tu cuenta profesional para cargar el caso: ").strip()
            if not entrada.isdecimal():
                raise ValueError("Tenés que indicar un ID numérico válido")
            id_solicitado = int(entrada)
            elegido = next((p for p in profesionales if p.id == id_solicitado), None)
    else:
        elegido = next((p for p in profesionales if p.id == id_solicitado), None)

    if elegido is None:
        raise ValueError("No se encontró una cuenta activa con ese ID")
    print(f"\nDestino: profesional {elegido.id} ({elegido.nombre} {elegido.apellido}).")
    return elegido


def main() -> None:
    parser = argparse.ArgumentParser(description="Carga un paciente ficticio completo en Neon")
    parser.add_argument("--validar", action="store_true", help="Solo valida el JSON, sin acceder a PostgreSQL")
    parser.add_argument("--profesional-id", type=int, help="Cuenta profesional propietaria del caso")
    args = parser.parse_args()

    datos = revisar_datos()
    cantidad_obs = sum(len(observaciones) for _, observaciones in datos["sesiones"])
    print(
        f"Caso válido: 1 paciente, 1 admisión, {len(datos['escolaridades'])} escolaridades, "
        f"{len(datos['profesionales_tratantes'])} profesionales intervinientes, "
        f"{len(datos['objetivos'])} objetivos, {len(datos['sesiones'])} sesiones, "
        f"{cantidad_obs} observaciones, {len(datos['informes'])} informes."
    )
    if args.validar:
        print("Solo validación: NO se escribió en la base de datos.")
        return

    if not os.environ.get("DATABASE_URL"):
        raise ValueError("Indicá DATABASE_URL de Neon como variable de entorno temporal")
    settings = load_settings()
    url = make_url(settings.database_url.get_secret_value())
    host = url.host or ""
    if (
        not host.endswith(".neon.tech")
        or "-pooler" in host.split(".")[0]
        or url.database != "seguimiento"
        or url.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}
    ):
        raise ValueError("Usá la conexión directa de Neon a seguimiento con SSL habilitado")
    print(f"\nBase de destino: {url.database} en {host} (Neon).")

    engine = build_engine(settings)
    try:
        with Session(engine) as session:
            profesional = elegir_profesional(session, args.profesional_id)
            confirmar = input("Para cargar el paciente ficticio escribí CARGAR: ").strip()
            if confirmar != "CARGAR":
                print("Cancelado. No se realizaron cambios.")
                return
            try:
                paciente_id = cargar(session, datos, profesional)
                session.commit()
            except Exception:
                session.rollback()
                raise
            print(f"\nCarga completa. Paciente: Martina Demo (ID {paciente_id}).")
            print("Abrí la aplicación y buscá 'Demo' entre tus pacientes.")
            print("Para probar Groq: informes → Nuevo → período 2026-04-09 a 2026-11-03 → Generar con IA.")
            print("Los audios y transcripciones NO se modificaron.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, ValidationError, OSError, json.JSONDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        # Evitamos mostrar credenciales y datos de conexión en errores de SQLAlchemy.
        print(f"No se pudo completar la carga ({type(error).__name__}). No hubo una carga parcial.", file=sys.stderr)
        sys.exit(1)
