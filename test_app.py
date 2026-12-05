"""Pruebas del inventario con una base de datos temporal."""

import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from app import create_app


class InventarioTest(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "pruebas.sqlite3"
        self.app = create_app({"TESTING": True, "SECRET_KEY": "p" * 40, "DATABASE": str(self.ruta)})
        cli = self.app.test_cli_runner()
        self.assertEqual(cli.invoke(args=["init-db"]).exit_code, 0)
        for nombre in ("cuenta_a", "cuenta_b"):
            salida = cli.invoke(args=["crear-usuario", nombre], input="clave-pruebas-01\nclave-pruebas-01\n")
            self.assertEqual(salida.exit_code, 0, salida.output)
        self.cliente = self.app.test_client()

    def token(self, cliente, ruta):
        respuesta = cliente.get(ruta)
        encontrado = re.search(r'name="csrf" value="([^"]+)"', respuesta.get_data(as_text=True))
        self.assertIsNotNone(encontrado)
        return encontrado.group(1)

    def entrar(self, cliente, nombre="cuenta_a", clave="clave-pruebas-01"):
        csrf = self.token(cliente, "/entrar")
        return cliente.post("/entrar", data={"csrf": csrf, "nombre": nombre, "clave": clave})

    def guardar(self, cliente, ruta="/articulos/nuevo", nombre="Cuaderno", cantidad="3", categoria="1"):
        csrf = self.token(cliente, ruta)
        return cliente.post(ruta, data={"csrf": csrf, "nombre": nombre, "cantidad": cantidad,
                                         "categoria_id": categoria})

    def test_crud_y_persistencia(self):
        self.assertEqual(self.entrar(self.cliente).status_code, 302)
        self.assertEqual(self.guardar(self.cliente).status_code, 302)
        self.assertIn("Cuaderno", self.cliente.get("/").get_data(as_text=True))
        self.assertEqual(self.guardar(self.cliente, "/articulos/1/editar", cantidad="5").status_code, 302)
        with closing(sqlite3.connect(self.ruta)) as conexion:
            self.assertEqual(conexion.execute("SELECT cantidad FROM articulos").fetchone(), (5,))
        ruta = "/articulos/1/eliminar"
        csrf = self.token(self.cliente, ruta)
        self.assertIn("Cuaderno", self.cliente.get("/").get_data(as_text=True))
        self.assertEqual(self.cliente.post(ruta, data={"csrf": csrf}).status_code, 302)
        self.assertNotIn("Cuaderno", self.cliente.get("/").get_data(as_text=True))

    def test_sesion_requerida(self):
        respuesta = self.cliente.get("/")
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta.location.endswith("/entrar"))

    def test_credencial_incorrecta(self):
        respuesta = self.entrar(self.cliente, clave="clave-incorrecta")
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(self.cliente.get("/").status_code, 302)

    def test_cierre_de_sesion(self):
        self.entrar(self.cliente)
        csrf = self.token(self.cliente, "/")
        self.assertEqual(self.cliente.post("/salir", data={"csrf": csrf}).status_code, 302)
        self.assertEqual(self.cliente.get("/").status_code, 302)

    def test_aislamiento_de_cuentas(self):
        self.entrar(self.cliente)
        self.guardar(self.cliente)
        otra = self.app.test_client()
        self.entrar(otra, "cuenta_b")
        self.assertNotIn("Cuaderno", otra.get("/").get_data(as_text=True))
        csrf = self.token(otra, "/")
        for accion in ("editar", "eliminar"):
            ruta = f"/articulos/1/{accion}"
            self.assertEqual(otra.get(ruta).status_code, 404)
            self.assertEqual(otra.post(ruta, data={"csrf": csrf}).status_code, 404)
        self.assertIn("Cuaderno", self.cliente.get("/").get_data(as_text=True))

    def test_validacion_en_servidor(self):
        self.entrar(self.cliente)
        for campos in ({"nombre": " "}, {"cantidad": "-1"}, {"cantidad": "1.5"}, {"categoria": "99"}):
            self.assertEqual(self.guardar(self.cliente, **campos).status_code, 400)
        self.assertIn("Todavía no tienes artículos", self.cliente.get("/").get_data(as_text=True))

    def test_token_obligatorio(self):
        self.entrar(self.cliente)
        self.assertEqual(self.cliente.post("/articulos/nuevo", data={}).status_code, 400)
        self.assertEqual(self.cliente.post("/salir", data={"csrf": "incorrecto"}).status_code, 400)
        self.assertEqual(self.cliente.get("/").status_code, 200)

    def test_texto_ordinario_con_caracteres_especiales(self):
        self.entrar(self.cliente)
        self.assertEqual(self.guardar(self.cliente, nombre="O'Brien & hijos").status_code, 302)
        self.assertIn("O&#39;Brien &amp; hijos", self.cliente.get("/").get_data(as_text=True))

    def test_restricciones_y_hash(self):
        with closing(sqlite3.connect(self.ruta)) as conexion:
            conexion.execute("PRAGMA foreign_keys = ON")
            clave = conexion.execute("SELECT clave_hash FROM usuarios").fetchone()[0]
            self.assertTrue(clave.startswith("scrypt:"))
            self.assertNotIn("clave-pruebas-01", clave)
            with self.assertRaises(sqlite3.IntegrityError):
                conexion.execute("INSERT INTO articulos VALUES (99, 1, 99, 'Prueba', 1)")
            with self.assertRaises(sqlite3.IntegrityError):
                conexion.execute("INSERT INTO articulos VALUES (99, 1, 1, 'Prueba', -1)")


if __name__ == "__main__":
    unittest.main()
