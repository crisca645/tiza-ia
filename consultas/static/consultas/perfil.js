"use strict";

(() => {
    const formulario = document.querySelector("#formulario-perfil");
    if (!formulario) {
        return;
    }

    const campoInstitucion = formulario.querySelector('[name="institution"]');
    const tokenCsrf = formulario.querySelector(
        'input[name="csrfmiddlewaretoken"]',
    );
    const estado = document.querySelector("#estado-perfil");

    function mostrarEstado(mensaje, estadoVisual) {
        estado.textContent = mensaje;
        estado.dataset.estado = estadoVisual;
    }

    formulario.addEventListener("submit", async (evento) => {
        evento.preventDefault();
        mostrarEstado("Guardando perfil...", "espera");

        try {
            const respuesta = await fetch("/cuenta/perfil/", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": tokenCsrf ? tokenCsrf.value : "",
                },
                body: JSON.stringify({
                    institution: campoInstitucion.value,
                }),
            });
            const datos = await respuesta.json();

            if (!respuesta.ok || !datos || datos.ok !== true) {
                throw new Error(
                    datos.mensaje || "No se pudo guardar el perfil.",
                );
            }
            mostrarEstado("Perfil guardado.", "exito");
        } catch (error) {
            mostrarEstado(
                error instanceof Error
                    ? error.message
                    : "No se pudo guardar el perfil. Inténtalo de nuevo.",
                "error",
            );
        }
    });
})();
