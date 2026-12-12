/* Project specific Javascript goes here. */
(function () {
  "use strict";

  window.forosNormalizarTexto = function (texto) {
    return (texto || "")
      .toString()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  };

  function obtenerCsrfToken() {
    const cookieToken = document.cookie
      .split("; ")
      .find((row) => row.startsWith("csrftoken="))
      ?.split("=")[1];
    if (cookieToken) {
      return decodeURIComponent(cookieToken);
    }
    const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return input ? input.value : "";
  }

  document.addEventListener("htmx:configRequest", (event) => {
    const csrfToken = obtenerCsrfToken();
    if (csrfToken) {
      event.detail.headers["X-CSRFToken"] = csrfToken;
    }
  });

  const errorBanner = document.getElementById("foros-htmx-error");
  const errorBannerTexto = document.getElementById("foros-htmx-error-texto");
  const errorBannerCerrar = document.getElementById("foros-htmx-error-cerrar");

  function ocultarErrorHtmx() {
    if (errorBanner) {
      errorBanner.classList.add("d-none");
    }
    if (errorBannerTexto) {
      errorBannerTexto.textContent = "";
    }
    document.querySelectorAll(".modal-htmx-error").forEach((el) => el.remove());
  }

  errorBannerCerrar?.addEventListener("click", ocultarErrorHtmx);

  function mostrarErrorHtmx(mensaje) {
    const modalBody = document.querySelector(".modal.show .modal-body");
    if (modalBody) {
      let alerta = modalBody.querySelector(".modal-htmx-error");
      if (!alerta) {
        alerta = document.createElement("div");
        alerta.className = "alert alert-danger small modal-htmx-error";
        alerta.setAttribute("role", "alert");
        modalBody.prepend(alerta);
      }
      alerta.textContent = mensaje;
      return;
    }
    if (!errorBanner) return;
    if (errorBannerTexto) {
      errorBannerTexto.textContent = mensaje;
    } else {
      errorBanner.textContent = mensaje;
    }
    errorBanner.classList.remove("d-none");
    const rect = errorBanner.getBoundingClientRect();
    if (rect.top < 0 || rect.bottom > window.innerHeight) {
      errorBanner.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  function mensajeErrorHtmxPorEstado(status) {
    if (status === 400) {
      return "Los datos enviados no son válidos. Revisá el formulario e intentá nuevamente.";
    }
    if (status === 401 || status === 403) {
      return "Tu sesión expiró o no tenés permiso para esta acción. Recargá la página para volver a ingresar.";
    }
    if (status === 404) {
      return "El registro solicitado ya no existe o fue eliminado.";
    }
    return "No se pudo completar la operación en el servidor. Intentá nuevamente en unos segundos.";
  }

  document.addEventListener("hidden.bs.modal", (event) => {
    event.target.querySelectorAll(".modal-htmx-error").forEach((el) => el.remove());
  });

  document.addEventListener("htmx:beforeRequest", ocultarErrorHtmx);
  document.addEventListener("htmx:responseError", (event) => {
    const status = event.detail?.xhr?.status || 0;
    mostrarErrorHtmx(mensajeErrorHtmxPorEstado(status));
  });
  document.addEventListener("htmx:sendError", () => {
    mostrarErrorHtmx(
      "Sin conexión con el servidor. Verificá tu red y volvé a intentarlo.",
    );
  });

  function sincronizarCalendarioConDia() {
    const dia = document.getElementById("agenda-dia");
    const calendario = document.getElementById("calendario");
    if (!dia || !calendario) return;
    const fechaActiva = dia.getAttribute("data-fecha");
    if (!fechaActiva) return;
    calendario.querySelectorAll(".cal-d[data-fecha]").forEach((celda) => {
      const esActual = celda.getAttribute("data-fecha") === fechaActiva;
      celda.classList.toggle("selected", esActual);
      if (esActual) {
        celda.setAttribute("aria-current", "date");
      } else {
        celda.removeAttribute("aria-current");
      }
    });
  }

  document.addEventListener("htmx:afterSettle", sincronizarCalendarioConDia);

  const confirmDialog = document.getElementById("foros-confirm-dialog");
  const confirmTitulo = document.getElementById("foros-confirm-titulo");
  const confirmMensaje = document.getElementById("foros-confirm-mensaje");
  const confirmCta = document.getElementById("foros-confirm-cta");

  function pedirConfirmacionNativa(texto, onConfirmar, opciones = {}) {
    if (
      confirmDialog &&
      confirmMensaje &&
      typeof confirmDialog.showModal === "function"
    ) {
      if (confirmTitulo) {
        confirmTitulo.textContent = opciones.titulo || "Confirmar acción";
      }
      if (confirmCta) {
        confirmCta.textContent = opciones.cta || "Confirmar";
      }
      confirmMensaje.textContent = texto;
      confirmDialog.returnValue = "cancelar";
      confirmDialog.showModal();
      const cancelar = confirmDialog.querySelector('button[value="cancelar"]');
      if (cancelar) cancelar.focus();
      confirmDialog.addEventListener(
        "close",
        () => {
          if (confirmDialog.returnValue === "confirmar") {
            onConfirmar();
          }
        },
        { once: true },
      );
    } else if (window.confirm(texto)) {
      onConfirmar();
    }
  }

  document.addEventListener("htmx:confirm", (event) => {
    if (!event.detail.question) return;
    event.preventDefault();
    const el = event.detail.elt;
    pedirConfirmacionNativa(
      event.detail.question,
      () => {
        event.detail.issueRequest(true);
      },
      {
        titulo: el?.dataset?.confirmarTitulo,
        cta: el?.dataset?.confirmarCta,
      },
    );
  });

  document.addEventListener("submit", (event) => {
    const form = event.target.closest("form[data-confirmar]");
    if (!form) return;
    if (form.dataset.confirmado === "1") {
      delete form.dataset.confirmado;
      return;
    }
    event.preventDefault();
    const texto = form.dataset.confirmar || "¿Confirmar esta acción?";
    pedirConfirmacionNativa(
      texto,
      () => {
        form.dataset.confirmado = "1";
        form.submit();
      },
      {
        titulo: form.dataset.confirmarTitulo,
        cta: form.dataset.confirmarCta,
      },
    );
  });

  const CLAVE_TEMA = "color-scheme";
  const mediaOscuro = window.matchMedia("(prefers-color-scheme: dark)");

  function leerTemaGuardado() {
    try {
      const valor = localStorage.getItem(CLAVE_TEMA);
      return valor === "dark" || valor === "light" ? valor : null;
    } catch {
      return null;
    }
  }

  function obtenerTemaSistema() {
    return mediaOscuro.matches ? "dark" : "light";
  }

  function aplicarTema(guardado) {
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) {
      meta.content = guardado || "light dark";
    }
    const efectivo = guardado || obtenerTemaSistema();
    document.documentElement.setAttribute("data-bs-theme", efectivo);

    const btn = document.getElementById("btnTemaForos");
    if (btn) {
      btn.title =
        efectivo === "dark" ? "Cambiar a modo claro" : "Cambiar a modo oscuro";
    }
  }

  const btnTema = document.getElementById("btnTemaForos");
  if (btnTema) {
    btnTema.addEventListener("click", () => {
      const guardado = leerTemaGuardado();
      const actual = guardado || obtenerTemaSistema();
      const objetivo = actual === "dark" ? "light" : "dark";
      const sistema = obtenerTemaSistema();

      if (objetivo !== sistema) {
        try {
          localStorage.setItem(CLAVE_TEMA, objetivo);
        } catch {}
        aplicarTema(objetivo);
      } else {
        try {
          localStorage.removeItem(CLAVE_TEMA);
        } catch {}
        aplicarTema(null);
      }
    });
  }

  mediaOscuro.addEventListener("change", () => {
    if (!leerTemaGuardado()) {
      aplicarTema(null);
    }
  });

  window.addEventListener("storage", (event) => {
    if (event.key === CLAVE_TEMA || event.key === null) {
      aplicarTema(leerTemaGuardado());
    }
  });

  aplicarTema(leerTemaGuardado());
})();
