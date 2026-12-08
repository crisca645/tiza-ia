"use strict";

(() => {
    const formulario = document.querySelector("#formulario-documento");
    if (!formulario) {
        return;
    }

    const campoTipo = formulario.querySelector('[name="tipo"]');
    const campoCaso = formulario.querySelector('[name="caso"]');
    const tokenCsrf = formulario.querySelector(
        'input[name="csrfmiddlewaretoken"]',
    );
    const botonEnvio = formulario.querySelector('button[type="submit"]');
    const estado = document.querySelector("#estado-documento");
    let temporizadorEspera = null;

    function mostrarEstado(mensaje, estadoVisual) {
        estado.textContent = mensaje;
        estado.dataset.estado = estadoVisual;
    }

    function detenerEspera() {
        if (temporizadorEspera !== null) {
            window.clearTimeout(temporizadorEspera);
            temporizadorEspera = null;
        }
    }

    formulario.addEventListener("submit", async (evento) => {
        evento.preventDefault();

        if (!campoCaso.value.trim()) {
            mostrarEstado("Describe el caso antes de generar el documento.", "error");
            campoCaso.focus();
            return;
        }

        botonEnvio.disabled = true;
        mostrarEstado("Generando el borrador...", "espera");
        temporizadorEspera = window.setTimeout(() => {
            mostrarEstado(
                "El borrador sigue generándose. Puedes esperar.",
                "espera-prolongada",
            );
        }, 10000);

        try {
            const respuestaHttp = await fetch("/api/documentos/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": tokenCsrf ? tokenCsrf.value : "",
                },
                body: JSON.stringify({
                    tipo: campoTipo.value,
                    caso: campoCaso.value,
                }),
            });

            let datos;
            try {
                datos = await respuestaHttp.json();
            } catch {
                datos = null;
            }

            if (!respuestaHttp.ok) {
                throw new Error(
                    datos?.mensaje ||
                        "No se pudo generar el documento. Inténtalo de nuevo.",
                );
            }
            if (!datos || typeof datos.conversation_id !== "string") {
                throw new Error(
                    "No se pudo generar un documento utilizable. Inténtalo de nuevo.",
                );
            }

            detenerEspera();
            mostrarEstado("Borrador listo. Abriéndolo...", "exito");
            window.location.assign(
                "/?c=" + encodeURIComponent(datos.conversation_id),
            );
        } catch (error) {
            detenerEspera();
            mostrarEstado(
                error instanceof Error
                    ? error.message
                    : "No se pudo generar el documento.",
                "error",
            );
            botonEnvio.disabled = false;
        }
    });
})();
