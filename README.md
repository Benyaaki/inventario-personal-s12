# Inventario personal

Proyecto de la semana 12 de Bases de Datos Relacionales. Cada usuario puede agregar, ver, editar y eliminar sus propios artículos. La aplicación usa Python, Flask y SQLite.

La demo en línea permite entrar y salir con dos cuentas de prueba. Cada una guarda sus artículos en el navegador. Para probar el inicio de sesión con contraseña y la base de datos SQLite, ejecuta la aplicación en tu equipo. [Abrir la demo](https://benyaaki.github.io/inventario-personal-s12/)

## Cómo ejecutarlo en Windows

Con Python 3.12 instalado, abre PowerShell en la carpeta del proyecto y ejecuta estos comandos en orden.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:INVENTARIO_CLAVE = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app crear-usuario benjamin
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8080 --call app:create_app
```

Cuando crees la cuenta, escribe dos veces una contraseña de 12 a 128 caracteres. Después, entra con esa cuenta. [Abrir el inventario local](http://127.0.0.1:8080/)

## Cómo probarlo

Agrega un cuaderno con cantidad 3, cambia la cantidad a 5 y elimina el artículo. Crea una segunda cuenta para comprobar que cada usuario ve su propio inventario.

Para ejecutar las pruebas automáticas, usa `.\.venv\Scripts\python.exe -m unittest -v`.

El código principal está en `app.py`. Las tablas se definen en `schema.sql` y los datos se guardan en `datos/inventario.sqlite3`.

## Despliegue con HTTPS

Si alojas la versión Flask en un servidor, usa `Caddyfile.ejemplo` con tu dominio y deja Waitress en `127.0.0.1:8080`. Configura `INVENTARIO_HTTPS=1` y el dominio en `INVENTARIO_HOSTS`. Guarda la clave de sesión y el archivo SQLite en el servidor para conservarlos al reiniciar. Limita los intentos de inicio de sesión antes de abrir el acceso público.
