"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

class Elemento {
    constructor() {
        this.dataset = {};
        this.disabled = false;
        this.value = "";
        this.textContent = "";
    }

    addEventListener(nombre, manejador) {
        this.manejadores = this.manejadores || {};
        this.manejadores[nombre] = manejador;
    }

    focus() {
        this.enfocado = true;
    }
}

function preparar(respuestaFetch, valorCaso = "Caso de prueba") {
    const tipo = new Elemento();
    tipo.value = "circular";
    const caso = new Elemento();
    caso.value = valorCaso;
    const token = new Elemento();
    token.value = "csrf-sintetico";
    const boton = new Elemento();
    const formulario = new Elemento();
    formulario.querySelector = (selector) =>
        ({
            '[name="tipo"]': tipo,
            '[name="caso"]': caso,
            'input[name="csrfmiddlewaretoken"]': token,
            'button[type="submit"]': boton,
        })[selector];
    const estado = new Elemento();
    const peticiones = [];
    const destinos = [];
    const contexto = {
        document: {
            querySelector: (selector) =>
                ({
                    "#formulario-documento": formulario,
                    "#estado-documento": estado,
                })[selector],
        },
        window: {
            setTimeout: () => 1,
            clearTimeout() {},
            location: { assign: (destino) => destinos.push(destino) },
        },
        fetch: async (url, opciones) => {
            peticiones.push({ url, opciones });
            return respuestaFetch;
        },
        encodeURIComponent,
        JSON,
    };
    const archivo = path.resolve(
        __dirname, "..", "..", "static", "consultas", "documentos.js",
    );
    vm.runInNewContext(fs.readFileSync(archivo, "utf8"), contexto, {
        filename: archivo,
    });
    return { formulario, estado, boton, caso, peticiones, destinos };
}

async function abreElBorradorGenerado() {
    const entorno = preparar({
        ok: true,
        json: async () => ({ conversation_id: "abc-123" }),
    });
    await entorno.formulario.manejadores.submit({ preventDefault() {} });

    assert.equal(entorno.peticiones[0].url, "/api/documentos/");
    assert.deepEqual(JSON.parse(entorno.peticiones[0].opciones.body), {
        tipo: "circular",
        caso: "Caso de prueba",
    });
    assert.equal(entorno.peticiones[0].opciones.headers["X-CSRFToken"], "csrf-sintetico");
    assert.deepEqual(entorno.destinos, ["/?c=abc-123"]);
    assert.equal(entorno.estado.dataset.estado, "exito");
}

async function muestraElErrorYReactivaElBoton() {
    const entorno = preparar({
        ok: false,
        json: async () => ({ mensaje: "La generación tardó demasiado." }),
    });
    await entorno.formulario.manejadores.submit({ preventDefault() {} });

    assert.equal(entorno.estado.dataset.estado, "error");
    assert.equal(entorno.estado.textContent, "La generación tardó demasiado.");
    assert.equal(entorno.boton.disabled, false);
    assert.deepEqual(entorno.destinos, []);
}

async function noEnviaUnCasoVacio() {
    const entorno = preparar({ ok: true, json: async () => ({}) }, "   ");
    await entorno.formulario.manejadores.submit({ preventDefault() {} });

    assert.equal(entorno.peticiones.length, 0);
    assert.equal(entorno.estado.dataset.estado, "error");
    assert.equal(entorno.caso.enfocado, true);
}

async function rechazaUnaRespuestaSinIdentificador() {
    const entorno = preparar({ ok: true, json: async () => ({}) });
    await entorno.formulario.manejadores.submit({ preventDefault() {} });

    assert.equal(entorno.estado.dataset.estado, "error");
    assert.deepEqual(entorno.destinos, []);
}

abreElBorradorGenerado()
    .then(muestraElErrorYReactivaElBoton)
    .then(noEnviaUnCasoVacio)
    .then(rechazaUnaRespuestaSinIdentificador)
    .catch((error) => {
        console.error(error);
        process.exitCode = 1;
    });
