const claveLocal = "inventario-personal-s12-v1";
const claveSesion = "inventario-personal-s12-cuenta";
// La cuenta A conserva los artículos guardados antes de agregar el inicio de sesión.
const cuentas = {
  a: { nombre: "Cuenta A", clave: claveLocal, inicial: [{ id: "ejemplo", nombre: "Cuaderno", categoria: "Papelería", cantidad: 3 }] },
  b: { nombre: "Cuenta B", clave: `${claveLocal}-b`, inicial: [] },
};
const acceso = document.querySelector("#acceso");
const inventario = document.querySelector("#inventario");
const selectorCuenta = document.querySelector("#cuenta");
const cerrarSesion = document.querySelector("#cerrar-sesion");
const cuentaActiva = document.querySelector("#cuenta-activa");
const filas = document.querySelector("#filas");
const tabla = document.querySelector("#tabla");
const vacio = document.querySelector("#vacio");
const estado = document.querySelector("#estado");
const editor = document.querySelector("#editor");
const confirmacion = document.querySelector("#confirmacion");
const formulario = document.querySelector("#formulario");
const nombre = document.querySelector("#nombre");
const categoria = document.querySelector("#categoria");
const cantidad = document.querySelector("#cantidad");
let cuenta = leerSesion();
let articulos = [];
let articuloActivo = null;

function leerSesion() {
  try {
    const id = window.sessionStorage.getItem(claveSesion);
    return Object.hasOwn(cuentas, id) ? cuentas[id] : null;
  } catch {
    return null;
  }
}

function cambiarSesion(id) {
  cuenta = id ? cuentas[id] : null;
  try {
    if (id) {
      window.sessionStorage.setItem(claveSesion, id);
    } else {
      window.sessionStorage.removeItem(claveSesion);
    }
  } catch {
    // Si el navegador bloquea el almacenamiento, el cambio dura hasta recargar.
  }
  mostrarSesion();
}

function mostrarSesion() {
  estado.hidden = true;
  articuloActivo = null;
  articulos = cuenta ? leerInventario() : [];
  cuentaActiva.textContent = cuenta ? `${cuenta.nombre} · Demo con datos guardados en este navegador` : "";
  acceso.hidden = Boolean(cuenta);
  inventario.hidden = !cuenta;
  cerrarSesion.hidden = !cuenta;
  renderizar();
}

function leerInventario() {
  try {
    const datos = window.localStorage.getItem(cuenta.clave);
    const guardados = datos === null ? cuenta.inicial : JSON.parse(datos);
    return Array.isArray(guardados) ? guardados : cuenta.inicial;
  } catch {
    mostrarEstado("No se pudo leer el inventario guardado en el navegador.");
    return cuenta.inicial;
  }
}

function mostrarEstado(mensaje) {
  estado.hidden = false;
  estado.textContent = mensaje;
}

function guardarInventario(nuevosArticulos, mensaje) {
  try {
    window.localStorage.setItem(cuenta.clave, JSON.stringify(nuevosArticulos));
  } catch {
    mostrarEstado("El navegador no pudo guardar los cambios.");
    return;
  }
  articulos = nuevosArticulos;
  renderizar();
  mostrarEstado(mensaje);
}

function botonAccion(texto, elemento, alPulsar) {
  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = "accion-tabla";
  boton.textContent = texto;
  boton.setAttribute("aria-label", `${texto} ${elemento.nombre}`);
  boton.addEventListener("click", () => alPulsar(elemento));
  return boton;
}

function renderizar() {
  const lista = articulos.slice().sort((a, b) => a.nombre.localeCompare(b.nombre, "es"));
  filas.replaceChildren();
  for (const articulo of lista) {
    const fila = filas.insertRow();
    fila.insertCell().textContent = articulo.nombre;
    fila.insertCell().textContent = articulo.categoria;
    fila.insertCell().textContent = articulo.cantidad;
    const acciones = document.createElement("div");
    acciones.className = "acciones";
    acciones.append(botonAccion("Editar", articulo, abrirEditor), botonAccion("Eliminar", articulo, abrirConfirmacion));
    fila.insertCell().append(acciones);
  }
  tabla.hidden = lista.length === 0;
  vacio.hidden = lista.length > 0;
}

function abrirEditor(articulo = null) {
  articuloActivo = articulo;
  document.querySelector("#titulo-editor").textContent = articulo ? "Editar artículo" : "Nuevo artículo";
  nombre.value = articulo?.nombre ?? "";
  nombre.setCustomValidity("");
  categoria.value = articulo?.categoria ?? "";
  cantidad.value = articulo?.cantidad ?? "";
  editor.showModal();
}

function abrirConfirmacion(articulo) {
  articuloActivo = articulo;
  document.querySelector("#mensaje-eliminar").textContent = `¿Quieres eliminar «${articulo.nombre}» del inventario?`;
  confirmacion.showModal();
}

nombre.addEventListener("input", () => nombre.setCustomValidity(""));
formulario.addEventListener("submit", (evento) => {
  evento.preventDefault();
  const nombreLimpio = nombre.value.trim();
  if (nombreLimpio.length === 0) {
    nombre.setCustomValidity("Escribe el nombre del artículo.");
    nombre.reportValidity();
    return;
  }
  const articulo = {
    id: articuloActivo?.id ?? window.crypto.randomUUID(),
    nombre: nombreLimpio,
    categoria: categoria.value,
    cantidad: cantidad.valueAsNumber,
  };
  const nuevoInventario = articuloActivo
    ? articulos.map((actual) => actual.id === articulo.id ? articulo : actual)
    : [...articulos, articulo];
  editor.close();
  guardarInventario(nuevoInventario, "Artículo guardado.");
});

document.querySelector("#formulario-eliminar").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const restante = articulos.filter((articulo) => articulo.id !== articuloActivo.id);
  confirmacion.close();
  guardarInventario(restante, "Artículo eliminado.");
});

document.querySelector("#nuevo").addEventListener("click", () => abrirEditor());
document.querySelector("#cancelar-editor").addEventListener("click", () => editor.close());
document.querySelector("#cancelar-eliminar").addEventListener("click", () => confirmacion.close());
document.querySelector("#formulario-acceso").addEventListener("submit", (evento) => {
  evento.preventDefault();
  if (Object.hasOwn(cuentas, selectorCuenta.value)) {
    cambiarSesion(selectorCuenta.value);
    document.querySelector("#titulo").focus();
  }
});
cerrarSesion.addEventListener("click", () => {
  cambiarSesion(null);
  selectorCuenta.focus();
});
mostrarSesion();
