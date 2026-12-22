import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from expochile import descarga
from expochile.descarga import ErrorDescarga, actualizar, leer_manifiesto, rutas_vigentes
from expochile.enlaces import Recurso


@pytest.fixture
def sitio(monkeypatch):
    """Servidor local: {ruta: contenido}, con el registro de las descargas."""
    monkeypatch.setattr(descarga, "ESPERA_S", 0)
    archivos: dict[str, bytes] = {}
    fallas: dict[str, int] = {}
    descargas: list[str] = []

    class Manejador(BaseHTTPRequestHandler):
        def responder(self, con_cuerpo):
            contenido = archivos.get(self.path)
            if contenido is None:
                self.send_error(404)
                return
            if con_cuerpo and fallas.get(self.path, 0) > 0:
                fallas[self.path] -= 1
                self.send_response(200)
                self.send_header("Content-Length", str(len(contenido) + 10))
                self.end_headers()
                self.wfile.write(contenido)
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(contenido)))
            self.send_header("ETag", f'"{hash(contenido)}"')
            self.end_headers()
            if con_cuerpo:
                descargas.append(self.path)
                self.wfile.write(contenido)

        def do_HEAD(self):
            self.responder(False)

        def do_GET(self):
            self.responder(True)

        def log_message(self, *args):
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{servidor.server_port}"
    yield url, archivos, fallas, descargas
    servidor.shutdown()
    servidor.server_close()


@pytest.fixture
def proyecto(sitio, tmp_path):
    url, archivos, *_ = sitio
    archivos["/a.csv"] = b"PERIODO;MES\n2024;1\n"
    recurso = Recurso("salidas_2024", "salidas", 2024, f"{url}/a.csv")
    crudos, manifiesto = tmp_path / "crudos", tmp_path / "manifest" / "descargas.csv"

    def ejecutar():
        return actualizar([recurso], crudos, manifiesto, informar=lambda _: None)

    return ejecutar, crudos, manifiesto


def test_segunda_ejecucion_no_descarga(sitio, proyecto):
    ejecutar, _, manifiesto = proyecto
    assert ejecutar()["nuevos"] == 1
    antes = manifiesto.read_bytes()
    assert ejecutar()["sin_cambios"] == 1
    assert sitio[3] == ["/a.csv"]
    assert manifiesto.read_bytes() == antes


def test_archivo_modificado_conserva_la_version_anterior(sitio, proyecto):
    ejecutar, crudos, manifiesto = proyecto
    ejecutar()
    primera = rutas_vigentes(manifiesto, crudos)["salidas_2024"]
    sitio[1]["/a.csv"] = b"PERIODO;MES\n2024;1\n2024;2\n"
    assert ejecutar()["modificados"] == 1
    segunda = rutas_vigentes(manifiesto, crudos)["salidas_2024"]
    assert primera != segunda
    assert primera.exists() and segunda.exists()
    assert len(leer_manifiesto(manifiesto)) == 2


def test_recupera_un_archivo_borrado_sin_duplicar_el_registro(proyecto):
    ejecutar, crudos, manifiesto = proyecto
    ejecutar()
    rutas_vigentes(manifiesto, crudos)["salidas_2024"].unlink()
    assert ejecutar()["recuperados"] == 1
    assert len(leer_manifiesto(manifiesto)) == 1


def test_archivo_local_alterado_detiene_el_proceso(proyecto):
    ejecutar, crudos, manifiesto = proyecto
    ejecutar()
    rutas_vigentes(manifiesto, crudos)["salidas_2024"].write_bytes(b"alterado")
    with pytest.raises(ErrorDescarga, match="no coincide con el SHA-256"):
        ejecutar()


def test_reintenta_una_descarga_incompleta(sitio, proyecto):
    ejecutar, crudos, _ = proyecto
    sitio[2]["/a.csv"] = 1
    assert ejecutar()["nuevos"] == 1
    assert not list(crudos.rglob("*.parcial"))


def test_descarga_siempre_incompleta(sitio, proyecto):
    ejecutar, crudos, manifiesto = proyecto
    sitio[2]["/a.csv"] = 99
    with pytest.raises(ErrorDescarga, match="incompleta"):
        ejecutar()
    assert not [r for r in crudos.rglob("*") if r.is_file()]
    assert not manifiesto.exists()


def test_rechaza_una_pagina_web(sitio, proyecto):
    ejecutar, *_ = proyecto
    sitio[1]["/a.csv"] = b"<!DOCTYPE html><p>Mantenimiento</p>"
    with pytest.raises(ErrorDescarga, match="página web"):
        ejecutar()


def test_archivo_inexistente(sitio, proyecto):
    ejecutar, *_ = proyecto
    del sitio[1]["/a.csv"]
    with pytest.raises(ErrorDescarga, match="HTTP 404"):
        ejecutar()
