"use strict";

(() => {
    const formulario = document.querySelector("#formulario-consulta");
    if (!formulario) {
        return;
    }

    const campoConsulta = formulario.querySelector('[name="consulta"]');
    const tokenCsrf = formulario.querySelector(
        'input[name="csrfmiddlewaretoken"]',
    );
    const botonEnvio = formulario.querySelector('button[type="submit"]');
    const estado = document.querySelector("#estado");
    const listaMensajes = document.querySelector("#mensajes");
    let identificadorConversacion = null;
    let temporizadorEspera = null;

    function mostrarEstado(mensaje, estadoVisual) {
        estado.textContent = mensaje;
        estado.dataset.estado = estadoVisual;
    }

    function agregarTextoConFormato(contenedor, contenido) {
        const patron = /\*\*([^*\n]+)\*\*|\*([^*\n]+)\*/g;
        let posicion = 0;
        let coincidencia;

        while ((coincidencia = patron.exec(contenido)) !== null) {
            if (coincidencia.index > posicion) {
                contenedor.append(
                    document.createTextNode(
                        contenido.slice(posicion, coincidencia.index),
                    ),
                );
            }

            const esNegrita = coincidencia[1] !== undefined;
            const elemento = document.createElement(esNegrita ? "strong" : "em");
            elemento.textContent = esNegrita
                ? coincidencia[1]
                : coincidencia[2];
            contenedor.append(elemento);
            posicion = patron.lastIndex;
        }

        if (posicion < contenido.length) {
            contenedor.append(
                document.createTextNode(contenido.slice(posicion)),
            );
        }
    }

    function agregarMarkdownSeguro(contenedor, contenido) {
        const lineas = contenido.replace(/\r\n?/g, "\n").split("\n");
        let lineasParrafo = [];
        let tipoLista = null;
        let elementosLista = [];

        function vaciarParrafo() {
            if (lineasParrafo.length === 0) {
                return;
            }

            const parrafo = document.createElement("p");
            lineasParrafo.forEach((linea, indice) => {
                if (indice > 0) {
                    parrafo.append(document.createElement("br"));
                }
                agregarTextoConFormato(parrafo, linea);
            });
            contenedor.append(parrafo);
            lineasParrafo = [];
        }

        function vaciarLista() {
            if (tipoLista === null) {
                return;
            }

            const lista = document.createElement(tipoLista);
            for (const contenidoElemento of elementosLista) {
                const elemento = document.createElement("li");
                agregarTextoConFormato(elemento, contenidoElemento);
                lista.append(elemento);
            }
            contenedor.append(lista);
            tipoLista = null;
            elementosLista = [];
        }

        for (const linea of lineas) {
            const encabezado = /^(#{1,3})\s+(.+?)\s*$/.exec(linea);
            if (encabezado) {
                vaciarLista();
                vaciarParrafo();
                const nivel = 6 - encabezado[1].length;
                const elemento = document.createElement(`h${nivel}`);
                agregarTextoConFormato(elemento, encabezado[2]);
                contenedor.append(elemento);
                continue;
            }

            if (/^\s*([-*_])\1{2,}\s*$/.test(linea)) {
                vaciarLista();
                vaciarParrafo();
                contenedor.append(document.createElement("hr"));
                continue;
            }

            const elementoLista = /^\s*(?:[-*]\s+|\d+\.\s+)(.*)$/.exec(
                linea,
            );
            if (elementoLista) {
                vaciarParrafo();
                const tipoDetectado = /^\s*\d+\.\s+/.test(linea) ? "ol" : "ul";
                if (tipoLista !== null && tipoLista !== tipoDetectado) {
                    vaciarLista();
                }
                tipoLista = tipoDetectado;
                elementosLista.push(elementoLista[1]);
                continue;
            }

            vaciarLista();
            if (linea.trim()) {
                lineasParrafo.push(linea);
            } else {
                vaciarParrafo();
            }
        }

        vaciarLista();
        vaciarParrafo();
    }

    function agregarMensaje(rol, contenido) {
        const elemento = document.createElement("li");
        const etiqueta = document.createElement("strong");
        const texto = document.createElement(rol === "user" ? "p" : "div");

        etiqueta.textContent = rol === "user" ? "Tu consulta" : "Respuesta";
        if (rol === "user") {
            texto.textContent = contenido;
        } else {
            texto.className = "respuesta-markdown";
            agregarMarkdownSeguro(texto, contenido);
        }
        elemento.append(etiqueta, texto);
        listaMensajes.append(elemento);
    }

    function cargarConversacionGuardada() {
        const origen = document.querySelector("#datos-conversacion");
        if (!origen) {
            return;
        }
        let datos;
        try {
            datos = JSON.parse(origen.textContent);
        } catch {
            return;
        }
        if (
            !datos ||
            typeof datos.id !== "string" ||
            !Array.isArray(datos.mensajes)
        ) {
            return;
        }
        identificadorConversacion = datos.id;
        for (const mensaje of datos.mensajes) {
            if (
                mensaje &&
                (mensaje.rol === "user" || mensaje.rol === "assistant") &&
                typeof mensaje.contenido === "string"
            ) {
                agregarMensaje(mensaje.rol, mensaje.contenido);
            }
        }
    }

    cargarConversacionGuardada();

    formulario.addEventListener("submit", async (evento) => {
        evento.preventDefault();
        const consulta = campoConsulta.value;

        if (!consulta.trim()) {
            mostrarEstado(
                "Escribe una consulta antes de enviarla.",
                "error",
            );
            campoConsulta.focus();
            return;
        }

        const datosSolicitud = { consulta };
        if (identificadorConversacion) {
            datosSolicitud.conversation_id = identificadorConversacion;
        }

        botonEnvio.disabled = true;
        mostrarEstado("Procesando tu consulta...", "espera");
        temporizadorEspera = window.setTimeout(() => {
            mostrarEstado(
                "La consulta sigue procesándose. Puedes esperar la respuesta.",
                "espera-prolongada",
            );
        }, 10000);

        try {
            const respuestaHttp = await fetch("/api/consultas/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": tokenCsrf ? tokenCsrf.value : "",
                },
                body: JSON.stringify(datosSolicitud),
            });

            let datosRespuesta;
            try {
                datosRespuesta = await respuestaHttp.json();
            } catch {
                datosRespuesta = null;
            }

            if (!respuestaHttp.ok) {
                throw new Error(
                    datosRespuesta?.mensaje ||
                        "No se pudo obtener una respuesta. Inténtalo de nuevo.",
                );
            }

            if (
                !datosRespuesta ||
                typeof datosRespuesta.conversation_id !== "string" ||
                typeof datosRespuesta.respuesta !== "string" ||
                !datosRespuesta.respuesta.trim()
            ) {
                throw new Error(
                    "No se pudo obtener una respuesta utilizable. Inténtalo de nuevo.",
                );
            }

            identificadorConversacion = datosRespuesta.conversation_id;
            agregarMensaje("user", consulta);
            agregarMensaje("assistant", datosRespuesta.respuesta);
            campoConsulta.value = "";
            mostrarEstado("Respuesta recibida.", "exito");
        } catch (error) {
            mostrarEstado(
                error instanceof Error
                    ? error.message
                    : "No se pudo enviar la consulta. Inténtalo de nuevo.",
                "error",
            );
        } finally {
            window.clearTimeout(temporizadorEspera);
            temporizadorEspera = null;
            botonEnvio.disabled = false;
        }
    });
})();
