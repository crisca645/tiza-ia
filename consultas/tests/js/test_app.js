"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

class ElementoFalso {
    constructor(etiqueta, tipoNodo = 1, texto = "") {
        this.tagName = etiqueta;
        this.nodeType = tipoNodo;
        this.childNodes = [];
        this.children = [];
        this.dataset = {};
        this.disabled = false;
        this.value = "";
        this._textContent = texto;

        Object.defineProperty(this, "innerHTML", {
            get() {
                return "";
            },
            set() {
                throw new Error("No se permite insertar HTML.");
            },
        });
    }

    append(...nodos) {
        for (const nodo of nodos) {
            this.childNodes.push(nodo);
            if (nodo.nodeType !== 3) {
                this.children.push(nodo);
            }
        }
    }

    addEventListener(nombre, manejador) {
        this.manejadores = this.manejadores || {};
        this.manejadores[nombre] = manejador;
    }

    set textContent(valor) {
        this._textContent = String(valor);
        this.childNodes = [];
        this.children = [];
    }

    get textContent() {
        return (
            this._textContent +
            this.childNodes.map((nodo) => nodo.textContent).join("")
        );
    }
}

async function comprobarRenderizado() {
    const nodos = [];
    const campo = new ElementoFalso("textarea");
    const consultaUsuario = '<script>alert("entrada")</script>';
    campo.value = consultaUsuario;
    const token = new ElementoFalso("input");
    token.value = "csrf-sintetico";
    const boton = new ElementoFalso("button");
    const formulario = new ElementoFalso("form");
    formulario.querySelector = (selector) =>
        ({
            '[name="consulta"]': campo,
            'input[name="csrfmiddlewaretoken"]': token,
            'button[type="submit"]': boton,
        })[selector];
    const estado = new ElementoFalso("p");
    const lista = new ElementoFalso("ol");

    const respuestaIa = [
        "### Título principal",
        "## Subtítulo",
        "# Sección",
        "---",
        "#### Encabezado no soportado",
        "",
        "línea inicial",
        "continuación de la misma idea",
        "",
        "**negrita** y *cursiva*",
        "- primer elemento",
        '- <script>alert("respuesta")</script>',
        "1. <img src=x onerror=alert(1)>",
        "línea final",
    ].join("\n");
    const documento = {
        querySelector(selector) {
            return {
                "#formulario-consulta": formulario,
                "#estado": estado,
                "#mensajes": lista,
            }[selector];
        },
        createElement(etiqueta) {
            const nodo = new ElementoFalso(etiqueta.toLowerCase());
            nodos.push(nodo);
            return nodo;
        },
        createTextNode(texto) {
            const nodo = new ElementoFalso("#text", 3, String(texto));
            nodos.push(nodo);
            return nodo;
        },
    };

    const archivoApp = path.resolve(
        __dirname,
        "..",
        "..",
        "static",
        "consultas",
        "app.js",
    );
    const contexto = {
        document: documento,
        window: {
            setTimeout() {
                return 1;
            },
            clearTimeout() {},
        },
        fetch: async () => ({
            ok: true,
            async json() {
                return {
                    conversation_id: "conversacion-sintetica",
                    respuesta: respuestaIa,
                };
            },
        }),
    };

    vm.runInNewContext(
        fs.readFileSync(archivoApp, "utf8"),
        contexto,
        { filename: archivoApp },
    );
    await formulario.manejadores.submit({ preventDefault() {} });

    const mensajes = lista.children;
    const textoUsuario = mensajes[0].children[1];
    const textoAsistente = mensajes[1].children[1];
    const encabezados = nodos
        .filter((nodo) => /^h[3-5]$/.test(nodo.tagName))
        .map((nodo) => [nodo.tagName, nodo.textContent]);
    const etiquetas = nodos
        .filter((nodo) => nodo.nodeType === 1)
        .map((nodo) => nodo.tagName);

    assert.equal(textoUsuario.textContent, consultaUsuario);
    assert.ok(textoAsistente.textContent.includes("<script>"));
    assert.ok(textoAsistente.textContent.includes("<img"));
    assert.deepEqual(encabezados, [
        ["h3", "Título principal"],
        ["h4", "Subtítulo"],
        ["h5", "Sección"],
    ]);
    for (const etiqueta of ["strong", "em", "ul", "ol", "li", "br"]) {
        assert.ok(etiquetas.includes(etiqueta), `Falta <${etiqueta}>.`);
    }
    assert.ok(etiquetas.includes("hr"));
    assert.ok(textoAsistente.textContent.includes("#### Encabezado no soportado"));
    assert.ok(!etiquetas.includes("script"));
    assert.ok(!etiquetas.includes("img"));
}

comprobarRenderizado().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
