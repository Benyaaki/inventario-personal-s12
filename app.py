"""Inventario personal con inicio de sesión y base de datos SQLite."""

import os
import re
import secrets
import sqlite3
from datetime import timedelta
from functools import wraps
from pathlib import Path

import click
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

ROOT = Path(__file__).resolve().parent
USUARIO = re.compile(r"[a-z0-9_.-]{3,32}")


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("INVENTARIO_CLAVE"),
        DATABASE=os.environ.get("INVENTARIO_DB", str(ROOT / "datos" / "inventario.sqlite3")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("INVENTARIO_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=16 * 1024,
        TRUSTED_HOSTS=os.environ.get("INVENTARIO_HOSTS", "localhost,127.0.0.1").split(","),
    )
    app.config.update(config or {})
    if len(app.config["SECRET_KEY"] or "") < 32:
        raise RuntimeError("Define INVENTARIO_CLAVE con un valor aleatorio de al menos 32 caracteres.")
    # Usa un hash de prueba si el usuario no existe para que la espera sea parecida.
    hash_ficticio = generate_password_hash(secrets.token_hex(24))

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"], timeout=5)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def cerrar_db(_error):
        conexion = g.pop("db", None)
        if conexion is not None:
            conexion.close()

    @app.cli.command("init-db")
    def init_db():
        """Crea las tablas y agrega las categorías iniciales."""
        Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
        db().executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        click.echo("Base de datos inicializada.")

    @app.cli.command("crear-usuario")
    @click.argument("nombre")
    @click.password_option(confirmation_prompt=True)
    def crear_usuario(nombre, password):
        """Crea una cuenta y guarda el hash de la contraseña."""
        nombre = nombre.strip().lower()
        if not USUARIO.fullmatch(nombre) or not 12 <= len(password) <= 128:
            raise click.ClickException("Nombre inválido o contraseña fuera del rango de 12 a 128 caracteres.")
        try:
            with db() as conexion:
                conexion.execute(
                    "INSERT INTO usuarios(nombre, clave_hash) VALUES (?, ?)",
                    (nombre, generate_password_hash(password)),
                )
        except sqlite3.IntegrityError as error:
            raise click.ClickException("La cuenta ya existe.") from error
        click.echo("Cuenta creada.")

    def token_csrf():
        return session.setdefault("csrf", secrets.token_urlsafe(32))

    @app.before_request
    def proteger_post():
        if request.method == "POST":
            esperado = session.get("csrf", "")
            recibido = request.form.get("csrf", "")
            if not esperado or not secrets.compare_digest(esperado.encode(), recibido.encode()):
                abort(400, "Formulario inválido. Vuelve a cargar la página.")

    app.jinja_env.globals["token_csrf"] = token_csrf

    @app.after_request
    def cabeceras(respuesta):
        respuesta.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'"
        )
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        if request.endpoint != "static":
            respuesta.headers["Cache-Control"] = "no-store"
        if app.config["SESSION_COOKIE_SECURE"]:
            respuesta.headers["Strict-Transport-Security"] = "max-age=31536000"
        return respuesta

    def requiere_sesion(vista):
        @wraps(vista)
        def protegida(*args, **kwargs):
            if "usuario_id" not in session:
                return redirect(url_for("entrar"))
            return vista(*args, **kwargs)
        return protegida

    @app.route("/entrar", methods=["GET", "POST"])
    def entrar():
        if request.method == "POST":
            nombre = request.form.get("nombre", "").strip().lower()
            clave = request.form.get("clave", "")
            if USUARIO.fullmatch(nombre) and 12 <= len(clave) <= 128:
                usuario = db().execute("SELECT * FROM usuarios WHERE nombre = ?", (nombre,)).fetchone()
                hash_guardado = usuario["clave_hash"] if usuario else hash_ficticio
                if check_password_hash(hash_guardado, clave) and usuario:
                    session.clear()
                    session.permanent = True
                    session["usuario_id"] = usuario["id"]
                    session["nombre"] = usuario["nombre"]
                    return redirect(url_for("lista"))
            return render_template("entrar.html", error="Usuario o contraseña incorrectos."), 401
        if "usuario_id" in session:
            return redirect(url_for("lista"))
        return render_template("entrar.html")

    @app.post("/salir")
    @requiere_sesion
    def salir():
        session.clear()
        return redirect(url_for("entrar"))

    @app.get("/")
    @requiere_sesion
    def lista():
        articulos = db().execute(
            "SELECT a.id, a.nombre, a.cantidad, c.nombre AS categoria "
            "FROM articulos a JOIN categorias c ON c.id = a.categoria_id "
            "WHERE a.usuario_id = ? ORDER BY a.nombre COLLATE NOCASE, a.id",
            (session["usuario_id"],),
        ).fetchall()
        return render_template("lista.html", articulos=articulos)

    def articulo_propio(id_articulo):
        if id_articulo > 2**63 - 1:
            abort(404)
        articulo = db().execute(
            "SELECT * FROM articulos WHERE id = ? AND usuario_id = ?",
            (id_articulo, session["usuario_id"]),
        ).fetchone()
        if articulo is None:
            abort(404)
        return articulo

    @app.route("/articulos/nuevo", methods=["GET", "POST"])
    @app.route("/articulos/<int:id_articulo>/editar", methods=["GET", "POST"])
    @requiere_sesion
    def editar(id_articulo=None):
        articulo = articulo_propio(id_articulo) if id_articulo is not None else {}
        categorias = db().execute("SELECT id, nombre FROM categorias ORDER BY nombre").fetchall()
        if request.method == "GET":
            return render_template("formulario.html", datos=articulo, categorias=categorias, id_articulo=id_articulo)

        datos = {
            "nombre": request.form.get("nombre", "").strip(),
            "cantidad": request.form.get("cantidad", ""),
            "categoria_id": request.form.get("categoria_id", ""),
        }
        errores = []
        if not 1 <= len(datos["nombre"]) <= 80:
            errores.append("Escribe un nombre de 1 a 80 caracteres.")
        if not re.fullmatch(r"[0-9]{1,4}", datos["cantidad"]):
            errores.append("La cantidad debe ser un entero de 0 a 9999.")
        if datos["categoria_id"] not in {str(categoria["id"]) for categoria in categorias}:
            errores.append("Selecciona una categoría disponible.")
        if errores:
            return render_template("formulario.html", datos=datos, categorias=categorias,
                                   id_articulo=id_articulo, errores=errores), 400

        campos = datos["nombre"], int(datos["cantidad"]), int(datos["categoria_id"])
        with db() as conexion:
            if id_articulo is None:
                conexion.execute(
                    "INSERT INTO articulos(nombre, cantidad, categoria_id, usuario_id) VALUES (?, ?, ?, ?)",
                    (*campos, session["usuario_id"]),
                )
            else:
                cambio = conexion.execute(
                    "UPDATE articulos SET nombre = ?, cantidad = ?, categoria_id = ? WHERE id = ? AND usuario_id = ?",
                    (*campos, id_articulo, session["usuario_id"]),
                )
                if cambio.rowcount == 0:
                    abort(404)
        flash("Artículo guardado.")
        return redirect(url_for("lista"))

    @app.route("/articulos/<int:id_articulo>/eliminar", methods=["GET", "POST"])
    @requiere_sesion
    def eliminar(id_articulo):
        articulo = articulo_propio(id_articulo)
        if request.method == "GET":
            return render_template("eliminar.html", articulo=articulo)
        with db() as conexion:
            cambio = conexion.execute(
                "DELETE FROM articulos WHERE id = ? AND usuario_id = ?",
                (id_articulo, session["usuario_id"]),
            )
            if cambio.rowcount == 0:
                abort(404)
        flash("Artículo eliminado.")
        return redirect(url_for("lista"))

    @app.errorhandler(400)
    @app.errorhandler(404)
    def mostrar_error(error):
        mensaje = "El registro solicitado no está disponible." if error.code == 404 else error.description
        return render_template("error.html", mensaje=mensaje), error.code

    return app
