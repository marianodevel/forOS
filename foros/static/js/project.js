/* Project specific Javascript goes here. */
(function () {
  "use strict";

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
