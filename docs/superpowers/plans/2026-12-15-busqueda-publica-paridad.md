# Búsqueda pública SIPED con paridad — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Llevar la pestaña “Búsquedas y reportes públicos” a paridad con el formulario SIPED original y permitir buscar/descargar un expediente público puntual.

**Architecture:** Se corrigen los contratos formulario→scraper, se agregan dos vistas proxy a la intranet (secretarías y listado PDF) con la sesión del usuario, y se generaliza el combobox accesible existente para selects de catálogo y expedientes públicos.

**Tech Stack:** Django, HTMX, JavaScript propio, Requests/BeautifulSoup, pytest, Docker.

**Spec:** `docs/superpowers/specs/2026-12-15-busqueda-publica-paridad-design.md`

## Global Constraints

- UI y mensajes en español.
- No tocar los cambios ajenos del working tree (contabilidad, `Causas.xlsx`, etc.).
- Tests siempre con Docker: `docker compose -f docker-compose.local.yml run --rm django pytest ...`.
- Las excepciones de dominio SIPED deben propagarse/atenderse; una cookie vencida devuelve HTML de login.
- No agregar dependencias JS nuevas.

## Review Focus

- Sesión vencida en secretarías o Listado: no debe devolverse HTML de login como si fuera datos/PDF.
- Secretaría sin dependencia o dependencia sin secretarías debe mostrar selector vacío sin romper la UI.
- Select público actualizado por HTMX: el combobox debe reconstruir opciones y conservar/limpiar la selección.
- Abogado con ~1000 opciones: el combobox debe renderizar como máximo el límite y exigir texto para refinar.
- Valores de fechas/orden/archivados: deben llegar idénticos al formulario original al scraper.

---

### Task 1: Formulario y scraper con paridad de valores

**Files:**
- Modify: `foros/siped/forms.py`
- Modify: `foros/siped/scraper_tasks.py`
- Modify: `foros/siped/views.py`
- Test: `foros/siped/tests/test_busqueda_publica.py`

**Interfaces:**
- Produces: `BusquedaAvanzadaForm.obtener_filtros() -> dict[str, Any]` con `abogado`, `id_abogado`, `txt_abogado` derivados; `raspar_busqueda_parametrizada(session, filtros)` respeta `ordenar_por`, `orden`, `id_secretaria`.

- [ ] **Step 1: Escribir tests fallidos**

```python
def test_form_choices_originales():
    form = BusquedaAvanzadaForm()
    assert list(form.fields["filtro_archivados"].choices)[1:] == [
        ("todos", "Todos"), ("solo_archivados", "Solo archivados"),
        ("excluir_archivados", "Excluir archivados"),
    ]
    assert [c[0] for c in form.fields["organismo_origen"].choices] == ["", "1", "2"]
    assert [c[0] for c in form.fields["ordenar_por"].choices] == [
        "", "exp_numero", "exp_fecha_alta", "exp_texto",
        "loc_nombre", "dpn_descripcion", "exp_anio",
    ]
    assert list(form.fields["fecha_alta_dia_desde"].choices)[:3] == [
        ("0", ""), ("1", "1"), ("2", "2"),
    ]
    assert list(form.fields["fecha_alta_mes_desde"].choices)[:3] == [
        ("", ""), ("1", "1"), ("2", "2"),
    ]

def test_obtener_filtros_deriva_abogado():
    form = BusquedaAvanzadaForm({"abogado": "2"})
    assert form.is_valid()
    filtros = form.obtener_filtros()
    assert filtros["id_abogado"] == "2"
    assert filtros["txt_abogado"] == ABOGADOS["2"]
    assert filtros["abogado"] == ABOGADOS["2"]

def test_scraper_reenvia_orden_fechas_secretaria_y_abogado(monkeypatch):
    # sesión falsa con respuesta HTML de tabla con una fila
    # verifica params capturados en session.get
```

- [ ] **Step 2: Correr tests para verlos fallar**

Run: `docker compose -f docker-compose.local.yml run --rm django pytest foros/siped/tests/test_busqueda_publica.py -q`
Expected: FAIL por choices/`obtener_filtros`/payload hardcodeado.

- [ ] **Step 3: Implementar**

En `BusquedaAvanzadaForm`:
- `id_dependencia` choices vacías; agregar `id_secretaria` ChoiceField con `[("", "Todas las secretarías")]`, widget con `id="id_secretaria"` y `data-buscador` cuando corresponda.
- `abogado`, `id_localidad`: agregar atributos `data-buscador-select` en widget (el wrapper se agrega en template).
- Choices exactos: `filtro_archivados` (`todos`, `solo_archivados`, `excluir_archivados`), `organismo_origen` vacío/`1` PRIVADO/`2` PUBLICO con initial `2`? El original parte vacío; dejar required=False sin initial o con initial `""`. `ordenar_por` vacío + 6 valores; `orden` `ASC`/`DESC` con labels del original; días `0`/`1..31` label sin cero; meses `""`/`1..12` sin cero; año placeholder.
- `obtener_filtros()` devuelve `cleaned_data` normalizado: si `abogado` tiene id, agrega `id_abogado`, `txt_abogado=ABOGADOS[id]`, `abogado=ABOGADOS[id]`; si vacío, los tres vacíos.

En `raspar_busqueda_parametrizada`:
- `id_secretaria`: filtros_usuario.get("id_secretaria","")
- `ordenar_por`: filtros_usuario.get("ordenar_por") or "exp_numero"
- `orden`: filtros_usuario.get("orden") or "ASC"
- resto de campos ya existentes passthrough.

En `iniciar_busqueda_avanzada`: usar `filtros = form.obtener_filtros()` al encolar.

- [ ] **Step 4: Correr tests y commit**

Run: `docker compose -f docker-compose.local.yml run --rm django pytest foros/siped/tests/test_busqueda_publica.py -q`
Expected: PASS.

```bash
git add foros/siped/forms.py foros/siped/scraper_tasks.py foros/siped/views.py foros/siped/tests/test_busqueda_publica.py
git commit -m "feat(siped): alinear formulario y payload de búsqueda pública"
```

---

### Task 2: Secretarías en vivo desde la intranet

**Files:**
- Modify: `foros/siped/parsers.py`
- Modify: `foros/siped/views.py`
- Modify: `foros/siped/urls.py`
- Test: `foros/siped/tests/test_busqueda_publica.py`

**Interfaces:**
- Produces: `parsear_opciones_secretarias(html_content: str) -> list[dict[str, str]]`; `GET siped:fragmento_secretarias` con `?id_dependencia=` devuelve `JsonResponse({"opciones": [{"value","label"}]})`.

- [ ] **Step 1: Tests fallidos**

```python
def test_parsear_opciones_secretarias_ignora_vacias():
    html = '<select name="id_secretaria"><option value=""></option><option value="12">SECRETARIA CIVIL</option></select>'
    assert parsear_opciones_secretarias(html) == [{"value": "12", "label": "SECRETARIA CIVIL"}]

def test_fragmento_secretarias_consulta_intranet(cliente, monkeypatch):
    # mock session_manager.crear_sesion_con_cookies + sesión.get -> HTML
    # assert url contiene secretaria.php?id_dependencia=9 y respuesta JSON

def test_fragmento_secretarias_sin_dependencia_devuelve_vacio(cliente):
    ...

def test_fragmento_secretarias_sesion_expirada(cliente, monkeypatch):
    # respuesta login -> 409/401 JSON con error, sin exponer HTML
```

- [ ] **Step 2: Ejecutar y ver fallar**

Run: `docker compose -f docker-compose.local.yml run --rm django pytest foros/siped/tests/test_busqueda_publica.py -q`
Expected: FAIL (función/vista ausente).

- [ ] **Step 3: Implementar**

- `parsear_opciones_secretarias`: BeautifulSoup, buscar `select` (preferentemente `name="id_secretaria"`), extraer `option` con value no vacío, texto con whitespace normalizado; si no hay select, buscar `option` sueltos.
- Vista `fragmento_secretarias` (`@siped_login_required`): si no hay `id_dependencia` → JSON vacío. Crear sesión con cookies de `request.session["siped_cookies"]`, `session.get(f"{BASE_URL}/siped/expediente/buscar/secretaria.php", params={"id_dependencia": ...}, timeout=30)`, `raise_for_status`, `verificar_respuesta_autenticada`, parsear `respuesta.content.decode("iso-8859-1", errors="replace")` (o `respuesta.text` si encoding correcto; usar content decode ISO para respetar original). En `SesionSIPEDExpirada` devolver `JsonResponse({"error": ...}, status=401)` y `HX-Redirect`/sesión limpiada? Seguir patrón `_respuesta_sesion_expirada` no aplica a JSON; limpiar sesión con `_limpiar_sesion_siped(request)` y devolver 401 con mensaje en español. En `RequestException` devolver 502 con mensaje.
- URL `path("fragmento/secretarias/", views.fragmento_secretarias, name="fragmento_secretarias")`.

- [ ] **Step 4: Tests + commit**

Run: `... pytest foros/siped/tests/test_busqueda_publica.py -q` → PASS.

```bash
git commit -am "feat(siped): cargar secretarías desde la intranet"
```

---

### Task 3: Formulario completo, buscadores y Listado PDF

**Files:**
- Modify: `foros/templates/siped/components/_tarjeta_busqueda_avanzada.html`
- Create: `foros/templates/siped/components/_select_buscable.html`
- Modify: `foros/siped/views.py`, `foros/siped/urls.py`
- Modify: `foros/static/siped/js/siped.js`
- Modify: `foros/static/css/project.css`
- Test: `foros/siped/tests/test_busqueda_publica.py`, `foros/siped/tests/test_ui_siped.py`

**Interfaces:**
- Consumes: `BusquedaAvanzadaForm.obtener_filtros()`, `parsear_opciones_secretarias`, endpoint secretarías.
- Produces: `GET siped:listado_publico` (proxy a `submitPDF2.php` con los filtros normalizados); combobox genérico `[data-buscador-select]` y cascada Localidad→Dependencia→Secretaría.

- [ ] **Step 1: Tests fallidos**

```python
def test_listado_publico_envia_filtros_y_devuelve_pdf(cliente, monkeypatch):
    # mock sesión GET submitPDF2.php, respuesta PDF
    # assert url/params, content-type application/pdf, content b"%PDF..."

def test_listado_publico_sesion_expirada(cliente, monkeypatch):
    # respuesta login -> 302 a login o 401, nunca PDF con login

def test_sincronizar_renderiza_todos_los_campos_y_buscadores(cliente):
    contenido = cliente.get(reverse("siped:sincronizar")).content.decode()
    for fragmento in ['name="id_secretaria"', 'name="juicio"',
                      'name="fecha_alta_dia_desde"', 'name="fecha_alta_mes_hasta"',
                      'name="ordenar_por"', 'name="orden"', 'name="dnij"',
                      'valor "solo_archivados"', 'value="exp_fecha_alta"',
                      'value="loc_nombre"', 'value="exp_anio"']:
        assert fragmento in contenido
    assert 'data-buscador-select="id_localidad"' in contenido
    assert 'data-buscador-select="id_abogado"' in contenido or 'data-buscador-select="id_abogado"' in contenido
    assert reverse("siped:listado_publico") in contenido
    assert 'target="_blank"' in contenido
```

- [ ] **Step 2: Ejecutar y ver fallar**

Run: `... pytest foros/siped/tests/test_ui_siped.py foros/siped/tests/test_busqueda_publica.py -q`
Expected: FAIL en campos/listado.

- [ ] **Step 3: Implementar**

- Vista `listado_publico` (`@siped_login_required`, GET): validar con `BusquedaAvanzadaForm(request.GET)`; si inválido devolver 400/mensaje. `filtros = form.obtener_filtros()`; armar sesión con cookies, `GET {BASE_URL}/siped/expediente/buscar/submitPDF2.php` con params de `filtros` normalizados (reutilizar helper `_payload_busqueda_publica(filtros)` extraído de scraper para DRY; si se extrae, usarlo también en scraper). `raise_for_status`, `verificar_respuesta_autenticada`; si respuesta contiene `%PDF` o content-type pdf devolver `HttpResponse(respuesta.content, content_type="application/pdf")` con `Content-Disposition: inline; filename="listado.pdf"` (o attachment? original opens new tab; inline). En `SesionSIPEDExpirada`: limpiar sesión y redirigir a login (GET no HTMX). En `RequestException`: 502 con mensaje en español.
- Plantilla: mostrar todos los campos en secciones/`details`:
  - Localidad (partial buscable), Dependencia, Secretaría (select con `data-buscador-select="id_secretaria"` + wrapper; o partial).
  - Expediente N°/Año/Incidente, Filtro archivados radios? Spec says radios; render radio inputs with names matching form field? Current ChoiceField select. To preserve form validation, change widget to `forms.RadioSelect` with choices, or render manually `name="filtro_archivados"` radios matching choices. Choose RadioSelect for parity. Need update test expecting radio values. `id_organismo_origen` select with options.
  - Juicio, Carátula (`texto`), Nivel de Acceso (`organismo_origen`).
  - Abogado partial buscable (id id_abogado; label full).
  - Justiciable DNI/Apellido/Nombre.
  - Fechas desde/hasta: selects día/mes + año input.
  - Ordenar por / Dirección selects.
  - Botones: Buscar (submit HTMX actual, label “Buscar y generar reporte”) y `<a href="{% url 'siped:listado_publico' %}" target="_blank" ...>` con `onclick`? No onclick allowed per UI test "onclick= not in contenido". To send current form filters via GET on new tab, need JS listener on form or button with `formaction` + `formmethod="get"` + `formtarget="_blank"` on a `<button type="submit">`: HTML supports formaction, formmethod, formtarget attributes. But the same form has hx-post on form; HTMX might intercept submit even with formaction. Could add `hx-boost="false"`? Or button with `type="submit" formaction="{% url 'siped:listado_publico' %}" formmethod="get" formtarget="_blank"` and `hx-post`? HTMX attaches to form submit; clicking submit triggers htmx. We can use JS to build URL into `<a id="btn-listado-publico" href="...">` and update on form changes, or JS click handler. Since test says no onclick inline; external JS is okay. Simpler: `<a id="btn-listado-publico" href="{% url 'siped:listado_publico' %}" target="_blank" rel="noopener">` and in JS on click, update href by serializing form? But navigation occurs after click; can update on `forminput`/change or before click. Add JS `inicializarListadoPublico()`: find link `#btn-listado-publico`, form; attach click listener that constructs URL with `new URL(link.href)` and `new FormData(form)` excluding csrf, set params. Also exclude disabled/empty? Fine. `window.open` default target blank works if href updated in click before navigation. Event listener runs before default action; good.
  - `form` must also include `id_secretaria`.
- Partial `_select_buscable.html` renders label + wrapper `data-buscador-select` + search UI + fallback select. Needs unique IDs; pass `campo`, `input_id`, `lista_id`, `estado_id`, `placeholder`, `singular`, `plural`, `vacio`. Keep accessible roles.
- JS: generalize existing initializer:
  - Query `[data-buscador-expediente], [data-buscador-select]`.
  - determine `selectId = wrapper.dataset.buscadorExpediente || wrapper.dataset.buscadorSelect`.
  - `modoSimple = Boolean(wrapper.dataset.buscadorSelect)`.
  - texts from dataset with private defaults.
  - cargarOpciones function; store actualizar function on wrapper; expose `wrapper._comboboxRefrescar`.
  - render simple list item vs rich card.
  - `inicializarCascadaDependencias` extend:
    - after populating deps, reset `depSel.value=""`; call combobox refresh on dep wrapper and clear secretaria. Need find wrappers by id: `document.querySelector(`[data-buscador-select="${id}"]`)` or store globally? Use helper `refrescarComboboxSelect(selectId)` exported inside IIFE.
    - Dependencia change: fetch `{% url 'siped:fragmento_secretarias' %}?id_dependencia=...`; abort previous; on response if ok populate secretaria select with placeholder + options; refresh combobox; if 401 redirect to login? Response JSON error; handle gracefully showing status maybe. Need URL passed via data attribute on form or hidden div `data-secretarias-url`. Add `data-secretarias-url="{% url 'siped:fragmento_secretarias' %}"` to `#dependencias-data`.
    - If dependency empty, clear options.
    - Also on init if dependencia already has value? Form initial empty; but preserve selected value when repopulating? On localidad change clear dep/secretaria. Fine.
- Ensure `inicializarBuscadorExpedienteIndividual` renamed or kept; existing tests selectors unchanged. `iniciarTodo` after swap should call refresh for existing wrappers. We can call `refrescarComboboxesExistentes()` inside `iniciarTodo` after initializer: for all wrappers with `_comboboxRefrescar` call it. But on first load, initializer sets refresh; then calling refresh would maybe duplicate? Make idempotent; set input selection etc. Could skip in same tick: flag via no; simpler only refresh in `htmx:afterSwap` listener before/after `iniciarTodo`? `iniciarTodo` itself is called on afterSwap. Add optional parameter? `document.addEventListener("htmx:afterSwap", () => { iniciarTodo(); refrescarComboboxes(); })`. But `iniciarTodo` already listener. We can add second listener or make `iniciarTodo` call refresh only after initial init; idempotent safe. Let's design refresh handles current options and preserves selection; calling on first load harmless. Fine.

- [ ] **Step 4: Tests + commit**

Run: full relevant test files; PASS.

```bash
git commit -am "feat(siped): completar formulario público, buscadores y listado PDF"
```

---

### Task 4: Combobox y validación del expediente público puntual

**Files:**
- Modify: `foros/siped/forms.py` (`DescargaPublicaForm` widget + metadata label)
- Modify: `foros/templates/siped/components/_tarjeta_busqueda_publica.html`
- Modify: `foros/siped/views.py` (`opciones_busqueda_avanzada`, `iniciar_descarga_publico`)
- Modify: `foros/static/siped/js/siped.js`
- Test: `foros/siped/tests/test_busqueda_publica.py`, `foros/siped/tests/test_ui_siped.py`

**Interfaces:**
- Consumes: combobox genérico y `wrapper._comboboxRefrescar`.
- Produces: select público con `ExpedienteSelectWidget`, wrapper `data-buscador-expediente="id_link_detalle_seleccionado"`, endpoint de opciones con metadata, validación de descarga por `DescargaPublicaForm`.

- [ ] **Step 1: Tests fallidos**

```python
def test_publico_usa_combobox_buscable_con_metadatos(cliente):
    Expediente.objects.create(usuario_asignado="abogado", numero_expediente="PUB/2025",
        caratula="PUBLICO UNO", origen="PUBLICO", link_detalle="https://intranet/detalle/pub-1",
        dependencia="JUZGADO 1", fecha_ult_mov=date(2025, 1, 2))
    contenido = cliente.get(reverse("siped:sincronizar")).content.decode()
    assert 'data-buscador-expediente="id_link_detalle_seleccionado"' in contenido
    assert 'data-numero="PUB/2025"' in contenido
    assert 'data-caratula="PUBLICO UNO"' in contenido
    assert 'data-dependencia="JUZGADO 1"' in contenido
    assert 'data-fecha="02/01/2025"' in contenido
    assert 'role="combobox"' in contenido

def test_opciones_busqueda_avanzada_incluye_metadatos(cliente):
    ... oob contains data-numero/data-caratula

def test_iniciar_descarga_publico_valida_seleccion(cliente):
    # POST link ajeno -> warning, no encola
    # POST link válido -> encola con link_detalle
```

- [ ] **Step 2: Ejecutar y ver fallar**

Run: `... pytest foros/siped/tests/test_ui_siped.py foros/siped/tests/test_busqueda_publica.py -q`
Expected: FAIL en markup/validación.

- [ ] **Step 3: Implementar**

- `DescargaPublicaForm` widget `ExpedienteSelectWidget(attrs={"class": "form-select", "required": True})`; label_from_instance `f"{numero_expediente} - {caratula}"`.
- `_tarjeta_busqueda_publica.html` reemplazar input-group plano por wrapper combobox (mismo patrón que `_tarjeta_descarga_pdf.html`), con input search, btn limpiar, botón submit `#btn-descargar-pdf-publico`, lista, estado, error y fallback hidden. Keep “Actualizar opciones” hx-get targeting select id; maybe `hx-swap="innerHTML"` default. Ensure OOB button still works; since combobox hid fallback, button is inside combobox? Need button ID exists once. Put `#btn-descargar-pdf-publico` inside search UI input-group. The OOB button replaces it.
- `opciones_busqueda_avanzada`: build options with metadata via `format_html` (data-numero, data-caratula, data-dependencia, data-fecha, escaped), placeholder. Use helper `_opciones_expedientes_publicos(usuario)` maybe shared with form? Could create function in views. Also include `format_html` with escaped values. Keep OOB button.
- `iniciar_descarga_publico`: `form = DescargaPublicaForm(request.POST, usuario=usuario)`; if not valid warn `"Debe seleccionar un expediente público válido."`; else `expediente = form.cleaned_data[...]`; `link_detalle = expediente.link_detalle`; if missing link warn. Continue.
- JS combobox already supports public when wrapper uses `data-buscador-expediente`; set text dataset attributes for "público" on wrapper. Refresh after HTMX swap from existing wrapper handler (task 3 generic). Need ensure the "Actualizar opciones" HTMX target select innerHTML is inside wrapper; after swap refresh called. Also when swap happens, combobox UI input may have previous text; refresh should update selected display if select.value else clear if no selected; if select value empty after options replaced, clear input/selection and state.
- Add tests for refresh? JS not unit tested; UI tests check markup. Fine.

- [ ] **Step 4: Tests + commit**

Run: `... pytest foros/siped/tests/test_ui_siped.py foros/siped/tests/test_busqueda_publica.py foros/siped/tests/test_orden_expedientes.py -q` → PASS.

```bash
git commit -am "feat(siped): selector buscable y descarga validada de expediente público"
```

---

### Task 5: Verificación final

- [ ] `docker compose -f docker-compose.local.yml run --rm django pytest`
- [ ] `docker compose -f docker-compose.local.yml run --rm django python ./manage.py check`
- [ ] `docker compose -f docker-compose.local.yml run --rm django ruff check foros/siped`
- [ ] Revisar que `git status` no incluya archivos ajenos (contabilidad, Causas.xlsx) en commits.
