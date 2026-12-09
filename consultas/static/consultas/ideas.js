"use strict";

(() => {
    const campo = document.querySelector("#consulta");
    const botones = document.querySelectorAll(".ideas-consulta button[data-ejemplo]");
    if (!campo || botones.length === 0) {
        return;
    }
    for (const boton of botones) {
        boton.addEventListener("click", () => {
            campo.value = boton.dataset.ejemplo;
            campo.focus();
        });
    }
})();
