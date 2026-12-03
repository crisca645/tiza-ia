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

    function agregarMensaje(rol, contenido) {
        const elemento = document.createElement("li");
        const etiqueta = document.createElement("strong");
        const texto = document.createElement("p");

        etiqueta.textContent = rol === "user" ? "Tu consulta" : "Respuesta";
        texto.textContent = contenido;
        elemento.append(etiqueta, texto);
        listaMensajes.append(elemento);
    }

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
