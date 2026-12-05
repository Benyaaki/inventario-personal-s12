PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE CHECK(length(nombre) BETWEEN 3 AND 32),
    clave_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS articulos (
    id INTEGER PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    categoria_id INTEGER NOT NULL REFERENCES categorias(id) ON DELETE RESTRICT,
    nombre TEXT NOT NULL CHECK(length(trim(nombre)) BETWEEN 1 AND 80),
    cantidad INTEGER NOT NULL CHECK(typeof(cantidad) = 'integer' AND cantidad BETWEEN 0 AND 9999)
);

CREATE INDEX IF NOT EXISTS idx_articulos_usuario ON articulos(usuario_id);
CREATE INDEX IF NOT EXISTS idx_articulos_categoria ON articulos(categoria_id);

INSERT OR IGNORE INTO categorias (id, nombre)
VALUES (1, 'Papelería'), (2, 'Tecnología'), (3, 'Otros');
