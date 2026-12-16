"""Carga de demostración optativa y aislada por cuenta profesional."""

from fastapi.testclient import TestClient
import pytest
from sqlmodel import Session, select

from app.core.config import Settings
from app.models import (
    Admision, Escolaridad, Informe, Objetivo, Observacion, Paciente,
    Profesional, ProfesionalTratante, Sesion,
)
from app.services import auth
from app.services.paciente_demo import revisar_datos


PASSWORD = "Password de prueba 123"


def registrar(client, email):
    return client.post('/api/auth/registro', json={
        'nombre': 'Nombre', 'apellido': 'Prueba', 'email': email,
        'password': PASSWORD,
    })


def autenticar(client, email):
    response = registrar(client, email)
    assert response.status_code == 201, response.text
    assert client.post('/api/auth/login', json={
        'email': email, 'password': PASSWORD,
    }).status_code == 200
    return response.json()['id']


def test_configuracion_demo(monkeypatch):
    monkeypatch.delenv('DEMO_AUTO_SEED', raising=False)
    opciones = {'_env_file': None, 'database_url': 'postgresql+psycopg://localhost/demo_test'}
    assert Settings(**opciones).demo_auto_seed is False
    monkeypatch.setenv('DEMO_AUTO_SEED', 'true')
    assert Settings(**opciones).demo_auto_seed is True


def test_caso_demo_valido():
    datos = revisar_datos()
    assert datos['paciente'].nombre == 'Martina'
    assert datos['paciente'].apellido == 'Demo'
    assert len(datos['sesiones']) == 15
    assert sum(len(obs) for _, obs in datos['sesiones']) == 27
    assert len(datos['objetivos']) == 5
    assert len(datos['informes']) == 2


@pytest.mark.integration
def test_demo_desactivada_y_cuentas_existentes(auth_app):
    auth_app.state.settings.demo_auto_seed = False
    with TestClient(auth_app) as client:
        autenticar(client, 'existente@example.com')
        assert client.get('/api/pacientes').json()['items'] == []
        auth_app.state.settings.demo_auto_seed = True
        assert client.get('/api/pacientes').json()['items'] == []
        assert registrar(client, 'existente@example.com').status_code == 409
        assert client.get('/api/pacientes').json()['items'] == []


@pytest.mark.integration
def test_demo_completa_independiente_para_cada_cuenta(auth_app):
    auth_app.state.settings.demo_auto_seed = True
    with TestClient(auth_app) as primero, TestClient(auth_app) as segundo:
        a = autenticar(primero, 'primero@example.com')
        b = autenticar(segundo, 'segundo@example.com')
        assert a != b
        ids = []
        for client, profesional_id in ((primero, a), (segundo, b)):
            pacientes = client.get('/api/pacientes').json()['items']
            assert len(pacientes) == 1
            paciente = pacientes[0]
            assert (paciente['nombre'], paciente['apellido']) == ('Martina', 'Demo')
            pid = paciente['id']
            ids.append(pid)
            with Session(auth_app.state.engine) as session:
                assert session.get(Paciente, pid).profesional_id == profesional_id
                for modelo, cantidad in ((Admision, 1), (Escolaridad, 2),
                                         (ProfesionalTratante, 2), (Objetivo, 5),
                                         (Sesion, 15), (Informe, 2)):
                    registros = session.exec(select(modelo).where(modelo.paciente_id == pid)).all()
                    assert len(registros) == cantidad
                objetivos = session.exec(select(Objetivo).where(Objetivo.paciente_id == pid)).all()
                sesiones = session.exec(select(Sesion).where(Sesion.paciente_id == pid)).all()
                objetivo_ids = {o.id for o in objetivos}
                observaciones = session.exec(select(Observacion).where(
                    Observacion.sesion_id.in_([s.id for s in sesiones]),
                )).all()
                assert len(observaciones) == 27
                assert any(o.objetivo_id is not None for o in observaciones)
                assert all(o.objetivo_id is None or o.objetivo_id in objetivo_ids for o in observaciones)
        assert ids[0] != ids[1]
        assert primero.get(f'/api/pacientes/{ids[1]}').status_code == 404
        assert segundo.get(f'/api/pacientes/{ids[0]}').status_code == 404
        assert primero.patch(f'/api/pacientes/{ids[0]}', json={'nombre': 'Modificada'}).status_code == 200
        assert segundo.get(f'/api/pacientes/{ids[1]}').json()['nombre'] == 'Martina'
        assert registrar(primero, 'primero@example.com').status_code == 409
        assert primero.get('/api/pacientes').json()['total'] == 1


@pytest.mark.integration
def test_error_demo_revierte_cuenta_y_todos_los_registros(auth_app, monkeypatch):
    auth_app.state.settings.demo_auto_seed = True
    cargar_original = auth.cargar

    def carga_fallida(session, datos, profesional):
        cargar_original(session, datos, profesional)
        raise RuntimeError('Fallo simulado después de cargar los datos')

    monkeypatch.setattr(auth, 'cargar', carga_fallida)
    with TestClient(auth_app, raise_server_exceptions=False) as client:
        assert registrar(client, 'fallo@example.com').status_code == 500
    with Session(auth_app.state.engine) as session:
        for modelo in (Profesional, Paciente, Admision, Escolaridad, ProfesionalTratante,
                       Objetivo, Sesion, Observacion, Informe):
            assert session.exec(select(modelo)).first() is None
    monkeypatch.setattr(auth, 'cargar', cargar_original)
    with TestClient(auth_app) as client:
        assert registrar(client, 'fallo@example.com').status_code == 201
