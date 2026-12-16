/* Comportamientos de la interfaz de escritorio de SIPED. */
(function () {
  "use strict";

  function inicializarToasts() {
    if (typeof window.bootstrap === "undefined" || !window.bootstrap.Toast) {
      return;
    }
    document.querySelectorAll(".siped-toast:not(.initialized)").forEach((toastEl) => {
      toastEl.classList.add("initialized");
      const esPersistente = toastEl.dataset.bsAutohide === "false";
      const delay = Number(toastEl.dataset.bsDelay || 5000);
      const toast = new window.bootstrap.Toast(toastEl, { autohide: false });
      toast.show();

      let temporizador = null;
      const programarCierre = () => {
        if (esPersistente) return;
        window.clearTimeout(temporizador);
        temporizador = window.setTimeout(() => {
          if (toastEl.contains(document.activeElement)) {
            return;
          }
          toast.hide();
        }, delay);
      };

      toastEl.addEventListener("focusin", () => {
        window.clearTimeout(temporizador);
      });
      toastEl.addEventListener("focusout", () => {
        if (!toastEl.contains(document.activeElement)) {
          programarCierre();
        }
      });
      toastEl.addEventListener("hidden.bs.toast", () => {
        window.clearTimeout(temporizador);
        toastEl.remove();
      });

      programarCierre();
    });
  }

  function manejarDescargaUnico() {
    const nodo = document.getElementById("estado_fase_unico");
    if (!nodo || !nodo.dataset.descargaBase) {
      return;
    }
    const flagKey = "siped_dl_fase_unico";
    if (window[flagKey]) {
      return;
    }
    window[flagKey] = true;

    const selectId = nodo.dataset.descargaSelect || "id_expediente_seleccionado";
    const select = document.getElementById(selectId);
    if (select && select.value) {
      const url = nodo.dataset.descargaBase.replace(
        "DUMMY_EXP",
        encodeURIComponent(select.value)
      );
      window.location.href = url;
    }

    window.setTimeout(() => {
      window[flagKey] = false;
    }, 5000);
  }

  function refrescarComboboxesExistentes(selectId, forzar) {
    document
      .querySelectorAll("[data-buscador-expediente], [data-buscador-select]")
      .forEach((wrapper) => {
        const id =
          wrapper.dataset.buscadorExpediente || wrapper.dataset.buscadorSelect;
        if (selectId && id !== selectId) {
          return;
        }
        if (typeof wrapper._comboboxRefrescar === "function") {
          wrapper._comboboxRefrescar(forzar);
        }
      });
  }

  function inicializarCascadaDependencias() {
    const depDataEl = document.getElementById("dependencias-data");
    const locSel = document.getElementById("id_localidad");
    const depSel = document.getElementById("id_dependencia");
    if (!depDataEl || !locSel || !depSel || depSel.dataset.cascadaLista === "1") {
      return;
    }
    depSel.dataset.cascadaLista = "1";

    let dependencias = {};
    try {
      dependencias = JSON.parse(depDataEl.dataset.dependencias || "{}");
    } catch (_error) {
      dependencias = {};
    }

    const dependenciasUrl = depDataEl.dataset.dependenciasUrl || "";
    const secretariasUrl = depDataEl.dataset.secretariasUrl || "";
    const loginUrl = depDataEl.dataset.loginUrl || "";
    const secretariaSel = document.getElementById("id_secretaria");
    let controladorDependencias = null;
    let solicitudDependencias = 0;
    let controladorSecretarias = null;
    let solicitudSecretarias = 0;

    function opcionesSecretariaBase(texto) {
      const vacia = document.createElement("option");
      vacia.value = "";
      vacia.textContent = texto || "Todas las secretarías";
      return [vacia];
    }

    function reemplazarSecretarias(opciones) {
      if (!secretariaSel) return;
      secretariaSel.value = "";
      secretariaSel.replaceChildren(...opciones);
      refrescarComboboxesExistentes("id_secretaria", true);
    }

    function limpiarSecretarias(texto) {
      if (!secretariaSel) return;
      if (controladorSecretarias) {
        controladorSecretarias.abort();
        controladorSecretarias = null;
      }
      solicitudSecretarias += 1;
      reemplazarSecretarias(opcionesSecretariaBase(texto));
    }

    function aplicarDependencias(opcionesDependencia) {
      const opciones = [];
      const opcionDefault = document.createElement("option");
      opcionDefault.value = "";
      opcionDefault.textContent = "Todas las dependencias";
      opciones.push(opcionDefault);

      opcionesDependencia.forEach((item) => {
        if (!item || !item.value) return;
        const opt = document.createElement("option");
        opt.value = String(item.value);
        opt.textContent = item.label || String(item.value);
        opciones.push(opt);
      });
      depSel.value = "";
      depSel.replaceChildren(...opciones);
      refrescarComboboxesExistentes("id_dependencia", true);
      limpiarSecretarias();
    }

    function dependenciasEstaticas(locId) {
      const deps = dependencias[String(locId)] || {};
      return Object.entries(deps).map(([id, nombre]) => ({
        value: id,
        label: nombre,
      }));
    }

    async function cargarDependencias(locId) {
      if (controladorDependencias) {
        controladorDependencias.abort();
        controladorDependencias = null;
      }
      const solicitudActual = ++solicitudDependencias;

      if (!locId) {
        aplicarDependencias([]);
        return;
      }

      const estaticas = dependenciasEstaticas(locId);
      if (!dependenciasUrl) {
        aplicarDependencias(estaticas);
        return;
      }

      // Mientras responde la intranet se muestran las dependencias del catálogo
      // local; la respuesta en vivo reemplaza la lista para reflejar cambios.
      aplicarDependencias(estaticas);
      controladorDependencias = new AbortController();
      try {
        const respuesta = await fetch(
          `${dependenciasUrl}?id_localidad=${encodeURIComponent(locId)}`,
          {
            headers: {
              Accept: "application/json",
              "X-Requested-With": "XMLHttpRequest",
            },
            signal: controladorDependencias.signal,
          }
        );

        if (solicitudActual !== solicitudDependencias) {
          return;
        }

        if (respuesta.status === 401) {
          if (loginUrl) {
            window.location.href = loginUrl;
          }
          return;
        }

        if (!respuesta.ok) {
          throw new Error(`HTTP ${respuesta.status}`);
        }

        const data = await respuesta.json();
        if (solicitudActual !== solicitudDependencias) {
          return;
        }

        aplicarDependencias(data.opciones || []);
      } catch (error) {
        if (error && error.name === "AbortError") {
          return;
        }
        // Se conserva el catálogo local como respaldo si la intranet falla.
      }
    }

    async function cargarSecretarias(depId) {
      if (!secretariaSel || !secretariasUrl) {
        return;
      }
      if (!depId) {
        limpiarSecretarias();
        return;
      }

      if (controladorSecretarias) {
        controladorSecretarias.abort();
      }
      controladorSecretarias = new AbortController();
      const solicitudActual = ++solicitudSecretarias;
      reemplazarSecretarias(opcionesSecretariaBase());

      try {
        const respuesta = await fetch(
          `${secretariasUrl}?id_dependencia=${encodeURIComponent(depId)}`,
          {
            headers: {
              Accept: "application/json",
              "X-Requested-With": "XMLHttpRequest",
            },
            signal: controladorSecretarias.signal,
          }
        );

        if (solicitudActual !== solicitudSecretarias) {
          return;
        }

        if (respuesta.status === 401) {
          if (loginUrl) {
            window.location.href = loginUrl;
          }
          return;
        }

        if (!respuesta.ok) {
          throw new Error(`HTTP ${respuesta.status}`);
        }

        const data = await respuesta.json();
        if (solicitudActual !== solicitudSecretarias) {
          return;
        }

        const opciones = opcionesSecretariaBase();
        (data.opciones || []).forEach((item) => {
          if (!item || !item.value) return;
          const opt = document.createElement("option");
          opt.value = String(item.value);
          opt.textContent = item.label || String(item.value);
          opciones.push(opt);
        });
        reemplazarSecretarias(opciones);
      } catch (error) {
        if (error && error.name === "AbortError") {
          return;
        }
        if (solicitudActual === solicitudSecretarias) {
          limpiarSecretarias("No se pudieron cargar las secretarías");
        }
      }
    }

    locSel.addEventListener("change", () => {
      cargarDependencias(locSel.value);
    });

    depSel.addEventListener("change", () => {
      cargarSecretarias(depSel.value);
    });

    if (locSel.value) {
      cargarDependencias(locSel.value);
    }
  }

  function inicializarCsvIndividual() {
    const botones = [
      document.getElementById("btn-exportar-csv-individual"),
      document.getElementById("btn-exportar-csv-individual-fallback"),
    ].filter(Boolean);
    const select = document.getElementById("select_csv_individual");
    const feedback = document.getElementById("error-csv-individual");
    if (botones.length === 0 || !select || select.dataset.csvListo === "1") {
      return;
    }
    select.dataset.csvListo = "1";

    const comboboxInput = select
      .closest("[data-buscador-expediente]")
      ?.querySelector('input[role="combobox"]');

    select.addEventListener("change", () => {
      if (feedback) {
        feedback.textContent = "";
        feedback.hidden = true;
      }
      select.removeAttribute("aria-invalid");
      comboboxInput?.removeAttribute("aria-invalid");
    });

    const exportarSeleccion = (btn) => {
      const exp = select.value;
      if (!exp) {
        if (feedback) {
          feedback.textContent = "Elegí un expediente privado de la lista.";
          feedback.hidden = false;
        }
        const campoObjetivo =
          comboboxInput && !comboboxInput.closest("[hidden]") ? comboboxInput : select;
        campoObjetivo.setAttribute("aria-invalid", "true");
        campoObjetivo.focus();
        return;
      }
      const baseUrl = btn.dataset.exportUrl;
      if (baseUrl) {
        window.location.href = `${baseUrl}?exp=${encodeURIComponent(exp)}`;
      }
    };

    botones.forEach((btn) => {
      btn.addEventListener("click", () => exportarSeleccion(btn));
    });
  }

  function inicializarRevelarPassword() {
    const btn = document.getElementById("revelar-password-desktop");
    if (!btn || btn.dataset.revelarListo === "1") {
      return;
    }
    btn.dataset.revelarListo = "1";

    btn.addEventListener("click", () => {
      const inputId = btn.dataset.targetInput || "id_password";
      const campo = document.getElementById(inputId);
      if (!campo) return;

      const visible = campo.type === "text";
      campo.type = visible ? "password" : "text";
      btn.setAttribute("aria-pressed", visible ? "false" : "true");
      btn.setAttribute(
        "aria-label",
        visible ? "Mostrar contraseña" : "Ocultar contraseña"
      );
      const icono = btn.querySelector("i");
      if (icono) {
        icono.classList.toggle("bi-eye", visible);
        icono.classList.toggle("bi-eye-slash", !visible);
      }
    });
  }

  function inicializarLoginSubmit() {
    const btnLogin = document.getElementById("revelar-password-desktop");
    const form = btnLogin ? btnLogin.closest("form") : null;
    if (!form || form.dataset.submitGuard === "1") {
      return;
    }
    form.dataset.submitGuard = "1";
    const submitBtn = form.querySelector('button[type="submit"]');
    if (!submitBtn) {
      return;
    }

    const restaurarBoton = () => {
      submitBtn.disabled = false;
      if (submitBtn.dataset.textoOriginal) {
        submitBtn.textContent = submitBtn.dataset.textoOriginal;
      }
    };

    form.addEventListener("submit", () => {
      if (!submitBtn.dataset.textoOriginal) {
        submitBtn.dataset.textoOriginal = submitBtn.textContent.trim();
      }
      submitBtn.disabled = true;
      const spinner = document.createElement("span");
      spinner.className = "spinner-border spinner-border-sm me-2";
      spinner.setAttribute("role", "status");
      spinner.setAttribute("aria-hidden", "true");
      submitBtn.replaceChildren(spinner, document.createTextNode("Ingresando…"));
    });

    window.addEventListener("pageshow", (event) => {
      if (event.persisted) {
        restaurarBoton();
      }
    });
  }

  function normalizarTextoBusqueda(texto) {
    return (texto || "")
      .toString()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function inicializarBuscadorExpedienteIndividual() {
    const MAX_RESULTADOS = 50;

    document
      .querySelectorAll("[data-buscador-expediente], [data-buscador-select]")
      .forEach((wrapper) => {
        if (wrapper.dataset.buscadorListo === "1") {
          return;
        }

        const esExpediente = wrapper.hasAttribute("data-buscador-expediente");
        const selectId =
          wrapper.dataset.buscadorExpediente || wrapper.dataset.buscadorSelect;
        const select = selectId ? document.getElementById(selectId) : null;
        const comboboxUi = wrapper.querySelector("[data-combobox-ui]");
        const fallback = wrapper.querySelector("[data-combobox-fallback]");
        const fallbackSubmit = wrapper.querySelector(
          "[data-combobox-fallback-submit]"
        );
        const input = wrapper.querySelector('input[role="combobox"]');
        const lista = wrapper.querySelector('ul[role="listbox"]');
        const btnLimpiar = wrapper.querySelector("[data-combobox-limpiar]");
        const estado = wrapper.querySelector("[data-combobox-estado]");
        const errorEl = wrapper.querySelector("[data-combobox-error]");
        const form = wrapper.closest("form");

        if (!select || !comboboxUi || !fallback || !input || !lista) {
          return;
        }

        wrapper.dataset.buscadorListo = "1";

        const config = {
          esExpediente,
          singular:
            wrapper.dataset.comboboxSingular ||
            (esExpediente ? "expediente privado" : "opción"),
          plural:
            wrapper.dataset.comboboxPlural ||
            (esExpediente ? "expedientes privados" : "opciones"),
          errorVacio:
            wrapper.dataset.comboboxErrorVacio ||
            (esExpediente
              ? "Elegí un expediente privado de la lista."
              : "Elegí una opción de la lista."),
          requerido: wrapper.dataset.comboboxRequerido !== "false",
          sinDatos: esExpediente
            ? `No hay ${wrapper.dataset.comboboxPlural || "expedientes privados"} sincronizados.`
            : `No hay ${wrapper.dataset.comboboxPlural || "opciones"} disponibles.`,
        };

        let opciones = [];
        let opcionesHtmlPrevio = select.innerHTML;
        let resultadosVisibles = [];
        let indiceActivo = -1;
        let listaAbierta = false;

        function cargarOpciones() {
          opciones = Array.from(select.options)
            .filter((opt) => opt.value !== "")
            .map((opt) => {
              const etiqueta = opt.textContent.trim();
              if (esExpediente) {
                const numero = opt.dataset.numero || opt.value;
                const caratula = opt.dataset.caratula || etiqueta;
                const dependencia = opt.dataset.dependencia || "";
                const fecha = opt.dataset.fecha || "";
                return {
                  value: opt.value,
                  numero,
                  caratula,
                  dependencia,
                  fecha,
                  etiqueta,
                  textoBusqueda: normalizarTextoBusqueda(
                    `${numero} ${caratula} ${dependencia} ${fecha} ${etiqueta}`
                  ),
                };
              }
              return {
                value: opt.value,
                numero: etiqueta,
                caratula: "",
                dependencia: "",
                fecha: "",
                etiqueta,
                textoBusqueda: normalizarTextoBusqueda(
                  `${etiqueta} ${opt.value}`
                ),
              };
            });
          opcionesHtmlPrevio = select.innerHTML;
        }

        cargarOpciones();

        // Mejora progresiva: ocultar el <select> nativo sin deshabilitarlo
        // para conservar el envío del campo en HTMX y la descarga automática.
        select.required = false;
        fallback.hidden = true;
        if (fallbackSubmit) {
          fallbackSubmit.disabled = true;
        }
        comboboxUi.hidden = false;

        function actualizarEstado(texto) {
          if (estado) {
            estado.textContent = texto;
          }
        }

        function mostrarError(mensaje) {
          if (errorEl) {
            errorEl.textContent = mensaje;
            errorEl.hidden = false;
          }
          input.setAttribute("aria-invalid", "true");
        }

        function limpiarError() {
          if (errorEl) {
            errorEl.textContent = "";
            errorEl.hidden = true;
          }
          input.removeAttribute("aria-invalid");
        }

        function estadoInicial() {
          if (opciones.length === 0) {
            return config.sinDatos;
          }
          return `${opciones.length} ${
            opciones.length === 1
              ? `${config.singular} disponible`
              : `${config.plural} disponibles`
          }`;
        }

        function cerrarLista() {
          listaAbierta = false;
          indiceActivo = -1;
          lista.hidden = true;
          input.setAttribute("aria-expanded", "false");
          input.removeAttribute("aria-activedescendant");
        }

        function actualizarOpcionActiva() {
          const nodos = lista.querySelectorAll('[role="option"]');
          nodos.forEach((nodo, idx) => {
            const activo = idx === indiceActivo;
            nodo.classList.toggle("active", activo);
            nodo.setAttribute(
              "aria-selected",
              activo || nodo.dataset.value === select.value ? "true" : "false"
            );
            if (activo) {
              input.setAttribute("aria-activedescendant", nodo.id);
              nodo.scrollIntoView({ block: "nearest" });
            }
          });
          if (indiceActivo < 0) {
            input.removeAttribute("aria-activedescendant");
          }
        }

        function filtrarOpciones(consulta) {
          const tokens = normalizarTextoBusqueda(consulta)
            .trim()
            .split(/\s+/)
            .filter(Boolean);
          if (tokens.length === 0) {
            return opciones;
          }
          return opciones.filter((item) =>
            tokens.every((token) => item.textoBusqueda.includes(token))
          );
        }

        function abrirLista(consulta, activarPrimero) {
          if (input.disabled) {
            return;
          }
          const consultaLimpia = (consulta || "").trim();
          const coincidencias = filtrarOpciones(consultaLimpia);
          resultadosVisibles = coincidencias.slice(0, MAX_RESULTADOS);
          lista.replaceChildren();

          if (resultadosVisibles.length === 0) {
            const vacio = document.createElement("li");
            vacio.className = "list-group-item small text-body-secondary";
            vacio.setAttribute("role", "presentation");
            vacio.textContent = consultaLimpia
              ? `Sin coincidencias para «${consultaLimpia}».`
              : config.sinDatos;
            lista.appendChild(vacio);
            indiceActivo = -1;
            actualizarEstado("Sin coincidencias");
          } else {
            resultadosVisibles.forEach((item, idx) => {
              const li = document.createElement("li");
              li.id = `${selectId}-opcion-${idx}`;
              li.className =
                "list-group-item list-group-item-action siped-combobox-opcion";
              li.setAttribute("role", "option");
              li.dataset.value = item.value;
              li.dataset.index = String(idx);
              li.setAttribute(
                "aria-selected",
                item.value === select.value ? "true" : "false"
              );

              if (esExpediente) {
                const cabecera = document.createElement("div");
                cabecera.className =
                  "d-flex justify-content-between align-items-baseline gap-2";

                const nroEl = document.createElement("span");
                nroEl.className = "fw-semibold text-break";
                nroEl.textContent = item.numero;
                cabecera.appendChild(nroEl);

                if (item.fecha) {
                  const fechaEl = document.createElement("span");
                  fechaEl.className = "siped-combobox-fecha text-nowrap";
                  fechaEl.textContent = item.fecha;
                  cabecera.appendChild(fechaEl);
                }

                const caratulaEl = document.createElement("div");
                caratulaEl.className = "small siped-combobox-caratula";
                caratulaEl.textContent = item.caratula;

                li.appendChild(cabecera);
                li.appendChild(caratulaEl);

                if (item.dependencia) {
                  const depEl = document.createElement("div");
                  depEl.className = "siped-combobox-meta";
                  depEl.textContent = item.dependencia;
                  li.appendChild(depEl);
                }
              } else {
                const etiquetaEl = document.createElement("span");
                etiquetaEl.className = "text-break";
                etiquetaEl.textContent = item.etiqueta;
                li.appendChild(etiquetaEl);
              }

              lista.appendChild(li);
            });

            indiceActivo = activarPrimero ? 0 : -1;

            if (consultaLimpia) {
              if (coincidencias.length > MAX_RESULTADOS) {
                actualizarEstado(
                  `Mostrando ${MAX_RESULTADOS} de ${coincidencias.length} coincidencias — escribí más texto para refinar`
                );
              } else {
                actualizarEstado(
                  `${coincidencias.length} ${
                    coincidencias.length === 1 ? "coincidencia" : "coincidencias"
                  } de ${opciones.length}`
                );
              }
            } else if (coincidencias.length > MAX_RESULTADOS) {
              if (esExpediente) {
                actualizarEstado(
                  `Mostrando los ${MAX_RESULTADOS} más recientes de ${opciones.length} ${config.plural} — escribí para buscar`
                );
              } else {
                actualizarEstado(
                  `Mostrando ${MAX_RESULTADOS} de ${opciones.length} ${config.plural} — escribí para buscar`
                );
              }
            } else {
              actualizarEstado(estadoInicial());
            }
          }

          listaAbierta = true;
          lista.hidden = false;
          input.setAttribute("aria-expanded", "true");
          actualizarOpcionActiva();
        }

        function actualizarSelect(valor) {
          const anterior = select.value;
          select.value = valor;
          if (anterior !== valor) {
            select.dispatchEvent(new Event("change", { bubbles: true }));
          }
        }

        function textoSeleccion(item) {
          return esExpediente
            ? `Seleccionado: ${item.numero}`
            : `Seleccionado: ${item.etiqueta}`;
        }

        function seleccionarOpcion(item) {
          actualizarSelect(item.value);
          input.value = item.etiqueta;
          if (btnLimpiar) {
            btnLimpiar.hidden = false;
          }
          limpiarError();
          cerrarLista();
          actualizarEstado(textoSeleccion(item));
        }

        function limpiarSeleccion(enfocar) {
          actualizarSelect("");
          input.value = "";
          if (btnLimpiar) {
            btnLimpiar.hidden = true;
          }
          limpiarError();
          actualizarEstado(estadoInicial());
          cerrarLista();
          if (enfocar) {
            input.focus();
          }
        }

        function validarSeleccion() {
          if (select.value) {
            limpiarError();
            return true;
          }
          if (!config.requerido && !input.value.trim()) {
            limpiarError();
            return true;
          }
          mostrarError(config.errorVacio);
          input.focus();
          return false;
        }

        function mostrarSeleccionActual() {
          if (select.value) {
            const actual = opciones.find((item) => item.value === select.value);
            if (actual) {
              input.value = actual.etiqueta;
              if (btnLimpiar) {
                btnLimpiar.hidden = false;
              }
              actualizarEstado(textoSeleccion(actual));
              return;
            }
          }
          input.value = "";
          if (btnLimpiar) {
            btnLimpiar.hidden = true;
          }
          actualizarEstado(estadoInicial());
        }

        mostrarSeleccionActual();

        wrapper._comboboxRefrescar = (forzar) => {
          const htmlActual = select.innerHTML;
          if (!forzar && htmlActual === opcionesHtmlPrevio) {
            return;
          }
          cargarOpciones();
          if (
            select.value &&
            !opciones.some((item) => item.value === select.value)
          ) {
            select.value = "";
          }
          cerrarLista();
          limpiarError();
          mostrarSeleccionActual();
        };

        input.addEventListener("focus", () => {
          if (!listaAbierta) {
            abrirLista(select.value ? "" : input.value, false);
          }
        });

        input.addEventListener("click", () => {
          if (!listaAbierta) {
            abrirLista(select.value ? "" : input.value, false);
          }
        });

        input.addEventListener("input", () => {
          limpiarError();
          if (select.value) {
            actualizarSelect("");
          }
          if (btnLimpiar) {
            btnLimpiar.hidden = !input.value.trim();
          }
          abrirLista(input.value, Boolean(input.value.trim()));
        });

        input.addEventListener("keydown", (event) => {
          if (event.key === "ArrowDown") {
            event.preventDefault();
            if (!listaAbierta) {
              abrirLista(select.value ? "" : input.value, false);
            }
            if (resultadosVisibles.length > 0) {
              indiceActivo =
                indiceActivo < resultadosVisibles.length - 1
                  ? indiceActivo + 1
                  : 0;
              actualizarOpcionActiva();
            }
            return;
          }

          if (event.key === "ArrowUp") {
            event.preventDefault();
            if (!listaAbierta) {
              abrirLista(select.value ? "" : input.value, false);
            }
            if (resultadosVisibles.length > 0) {
              indiceActivo =
                indiceActivo > 0
                  ? indiceActivo - 1
                  : resultadosVisibles.length - 1;
              actualizarOpcionActiva();
            }
            return;
          }

          if (event.key === "Enter") {
            // Evitar confirmación prematura durante composición IME (incluido Safari).
            if (event.isComposing || event.keyCode === 229) {
              event.preventDefault();
              return;
            }
            if (listaAbierta && indiceActivo >= 0 && resultadosVisibles[indiceActivo]) {
              event.preventDefault();
              seleccionarOpcion(resultadosVisibles[indiceActivo]);
              return;
            }
            if (listaAbierta && resultadosVisibles.length === 1) {
              event.preventDefault();
              seleccionarOpcion(resultadosVisibles[0]);
              return;
            }
            if (!select.value && (config.requerido || input.value.trim())) {
              event.preventDefault();
              mostrarError(config.errorVacio);
            }
            return;
          }

          if (event.key === "Escape") {
            if (listaAbierta) {
              event.preventDefault();
              cerrarLista();
            } else if (input.value) {
              event.preventDefault();
              limpiarSeleccion(false);
            }
          }
        });

        lista.addEventListener("mousedown", (event) => {
          if (event.target.closest('[role="option"]')) {
            event.preventDefault();
          }
        });

        lista.addEventListener("click", (event) => {
          const opcionEl = event.target.closest('[role="option"]');
          if (!opcionEl) {
            return;
          }
          const idx = Number(opcionEl.dataset.index);
          if (!Number.isNaN(idx) && resultadosVisibles[idx]) {
            seleccionarOpcion(resultadosVisibles[idx]);
            input.focus();
          }
        });

        if (btnLimpiar) {
          btnLimpiar.addEventListener("click", () => {
            limpiarSeleccion(true);
            abrirLista("", false);
          });
        }

        wrapper.addEventListener("focusout", (event) => {
          if (!wrapper.contains(event.relatedTarget)) {
            cerrarLista();
          }
        });

        document.addEventListener("click", (event) => {
          if (listaAbierta && !wrapper.contains(event.target)) {
            cerrarLista();
          }
        });

        if (form) {
          form.addEventListener(
            "submit",
            (event) => {
              if (!validarSeleccion()) {
                event.preventDefault();
                event.stopImmediatePropagation();
              }
            },
            true
          );

          form.addEventListener("htmx:beforeRequest", (event) => {
            if (!validarSeleccion()) {
              event.preventDefault();
            }
          });
        }
      });
  }

  function inicializarListadoPublico() {
    const link = document.getElementById("btn-listado-publico");
    if (!link || link.dataset.listadoListo === "1") {
      return;
    }
    const form = link.closest("form");
    if (!form) {
      return;
    }
    link.dataset.listadoListo = "1";
    link.addEventListener("click", () => {
      const url = new URL(link.href, window.location.origin);
      const params = new URLSearchParams();
      new FormData(form).forEach((value, key) => {
        if (key === "csrfmiddlewaretoken") {
          return;
        }
        if (typeof value === "string") {
          params.append(key, value);
        }
      });
      url.search = params.toString();
      link.href = url.toString();
    });
  }

  function iniciarTodo() {
    inicializarToasts();
    manejarDescargaUnico();
    inicializarCascadaDependencias();
    inicializarCsvIndividual();
    inicializarBuscadorExpedienteIndividual();
    refrescarComboboxesExistentes();
    inicializarListadoPublico();
    inicializarRevelarPassword();
    inicializarLoginSubmit();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", iniciarTodo);
  } else {
    iniciarTodo();
  }
  document.addEventListener("htmx:afterSwap", iniciarTodo);
})();
