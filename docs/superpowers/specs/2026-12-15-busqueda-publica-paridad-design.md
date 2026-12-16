# Búsqueda pública SIPED con paridad respecto del original

Fecha: 2026-12-15

## Intención y por qué

La pestaña **“Búsquedas y reportes públicos”** de SIPED quedó con un subconjunto
del formulario de búsqueda pública de la intranet original y con un selector de
expedientes públicos que no permite encontrar y descargar un expediente puntual
con comodidad. El usuario pidió que la pestaña replique todas las opciones del
SIPED original (HTML provisto) y que el dropdown de expedientes tenga buscador.

## Objetivos

1. **Paridad del formulario público** con el formulario original:
   - Localidad (buscable), Dependencia (dependiente de localidad, cargada
     desde `dependencia.php` igual que el AJAX original) y Secretaría
     (dependiente de dependencia, cargada desde `secretaria.php`).
   - Expediente: N°, Año, Incidente.
   - Filtrar por: radios `todos` / `solo_archivados` / `excluir_archivados`.
   - Juicio (`TIPOS_JUICIO`), Carátula (`texto`), Nivel de acceso
     (`organismo_origen`: vacío / `1` PRIVADO / `2` PUBLICO).
   - Abogado buscable (`ABOGADOS`); enviar `abogado`, `id_abogado` y
     `txt_abogado` como el original.
   - Justiciable: DNI, Apellido, Nombre/s.
   - Fechas de alta desde/hasta con valores del original (día `0`/`1..31`,
     mes vacío o `1..12`, año texto).
   - Ordenar por: `exp_numero`, `exp_fecha_alta`, `exp_texto`, `loc_nombre`,
     `dpn_descripcion`, `exp_anio`; Dirección `ASC`/`DESC`.
   - Botones **Buscar** (reporte CSV como hoy) y **Listado** (PDF de la
     intranet `submitPDF2.php` abierto en pestaña nueva).
2. **Envío fiel al scraper**: `raspar_busqueda_parametrizada` debe reenviar
   todos los filtros con los nombres y valores originales; eliminar el
   hardcodeo de `ordenar_por`/`orden` y enviar `id_secretaria`.
3. **Descarga de un expediente público puntual**: el select de “Acceso Público →
   Opción 2” debe ser un combobox buscable (número, carátula, dependencia,
   fecha), refrescable tras una búsqueda, y permitir lanzar la descarga del
   expediente seleccionado.
4. **Controles buscables** en Localidad y Abogado como en el original.

## No objetivos

- No se cambia el comportamiento de los formularios privados, salvo la
  refactorización del combobox para reutilizarlo sin regresiones.
- No se agregan dependencias JS nuevas (se reutiliza el patrón accesible propio).
- No se tocan los cambios ajenos presentes en el working tree (contabilidad).

## Restricciones

- UI y mensajes en español.
- Sesión SIPED activa y cookies en `request.session["siped_cookies"]`; las
  excepciones de dominio (`SesionSIPEDExpirada`) se propagan/atienden como el
  resto de la app.
- Tests con Docker vía `pytest` y `manage.py check`.
- El formulario original usa GET contra `submit.php` y `submitPDF2.php`.

## Enfoques considerados

1. **Paridad funcional completa (elegido)**: exponer todos los campos con los
   valores originales, corregir el contrato form→scraper, proxy server-side para
   Secretaría y Listado PDF, y combobox reutilizable para todos los selects
   buscables.
2. **Solo maquetado**: mostrar campos faltantes sin corregir valores/hardcodeos
   del scraper; se descarta porque varios filtros no funcionarían.
3. **Replicar el HTML/AJAX tal cual**: portar bootstrap-select y endpoints
   externos desde el navegador; se descarta porque el navegador no tiene la
   sesión de la intranet y rompería el patrón progresivo/accesible actual.

## Diseño

### Catálogo de Dependencias y Secretarías

No se versiona un catálogo estático: la app los trae en vivo de la intranet con
la sesión SIPED del usuario, igual que el AJAX original (el catálogo local de
dependencias queda solo como respaldo visual mientras responde la red).
- Nuevas vistas `GET siped:fragmento_dependencias?id_localidad=<id>` y
  `GET siped:fragmento_secretarias?id_dependencia=<id>` (login requerido):
  arman un `requests.Session` con las cookies de
  `request.session["siped_cookies"]`, consultan
  `{BASE_URL}/siped/expediente/buscar/dependencia.php` y
  `{BASE_URL}/siped/expediente/buscar/secretaria.php` con el parámetro real
  `DEP_id`, verifican sesión con `verificar_respuesta_autenticada`, parsean las
  `<option value="...">` (manejo de ISO-8859-1) y devuelven JSON
  `{"opciones": [...]}`. Si falta el id, devuelven lista vacía.
- El front actualiza Dependencia al cambiar Localidad y Secretaría al cambiar
  Dependencia; ambos selects son buscables.

### Formulario y contrato con el scraper

- `BusquedaAvanzadaForm` alineado al original: choices/labels de
  `filtro_archivados`, `organismo_origen`, `ordenar_por`, `orden`, fechas
  (días/meses sin cero inicial) y `abogado`.
- La plantilla `_tarjeta_busqueda_avanzada.html` muestra todos los bloques en
  secciones desplegables cómodas (Secretaría, Juicio, Abogado, Justiciable,
  Fechas, Estado, Acceso, Orden), conservando el estilo actual.
- `iniciar_busqueda_avanzada` limpia el form y deriva el payload de abogado:
  `id_abogado` = id seleccionado, `txt_abogado` = texto de la opción,
  `abogado` = texto completo, como el JS original.
- `raspar_busqueda_parametrizada` usa los valores recibidos para
  `ordenar_por`, `orden` e `id_secretaria`, sin pisarlos.

### Botón Listado (PDF)

- Nueva vista `siped:listado_publico` que recibe los filtros del formulario vía
  GET, los normaliza como el scraper y hace GET a
  `{BASE_URL}/siped/expediente/buscar/submitPDF2.php` con la sesión del usuario;
  valida que la respuesta sea realmente PDF (cabecera `%PDF` dentro de los
  primeros 1024 bytes) y lo devuelve inline.
- En la plantilla, “Buscar” sigue lanzando la tarea HTMX/CSV; “Listado” se abre
  en pestaña nueva contra la vista anterior.

### Combobox buscable reutilizable

- Se generaliza el combobox accesible ya existente en `siped.js` (role
  combobox/listbox, normalización sin tildes, varios términos, teclado
  IME-safe, limpieza, fallback nativo) para inicializarse sobre cualquier
  `<select>` marcado con atributos `data-*` (textos singular/plural,
  placeholder, límite de resultados).
- Se aplica a:
  - Localidad y Abogado (búsqueda local sobre las opciones ya renderizadas).
  - Select de expediente público en “Acceso Público → Opción 2”, enriquecido
    con `ExpedienteSelectWidget` (número, carátula, dependencia, fecha).
- El combobox de expedientes privados conserva su comportamiento y textos.

### Refresco del selector público y descarga puntual

- `DescargaPublicaForm` usa `ExpedienteSelectWidget` para adjuntar metadatos a
  cada opción.
- “Actualizar opciones” mantiene el endpoint existente con `<option>` + botón
  OOB, y el combobox escucha el swap para reconstruir su lista y estado sin
  recargar la página.
- `iniciar_descarga_publico` valida la selección con `DescargaPublicaForm`
  antes de encolar la tarea; la descarga del expediente puntual sigue usando la
  tarea existente.

## Pruebas

- Formulario: valores/choices exactos del original y derivación de abogado.
- Scraper: payload passthrough (orden, fechas, secretaría, archivados,
  abogado) con sesión mockeada.
- Vistas: secretarías (parsing, sesión expirada), listado PDF (URL/params,
  respuesta binaria, sesión expirada), validación de descarga pública.
- UI: todos los campos presentes con valores correctos, markup de combobox en
  los tres selects buscables y en el público, OOB preservado.
- Ejecutar `pytest`, `manage.py check` y `ruff` dentro de Docker.

## Validación contra la intranet real

- `secretaria.php` y `dependencia.php` reciben el parámetro `DEP_id` (no
  `id_dependencia`/`id_localidad`); el front y los proxies ya lo envían así.
- `secretaria.php?DEP_id=9` devuelve un `<select name="id_secretaria">` con
  opciones (`SECRETARIA NRO. DOS`, `SECRETARIA NRO. UNO`) y el parser las
  extrae; `dependencia.php?DEP_id=18` devuelve el `<select>` de dependencias
  de la localidad.
- `dependencia.php` envía UTF-8 en el cuerpo y en el header
  (`Content-Type: text/html; charset=UTF-8`) aunque el HTML conserve un meta
  ISO-8859-1; se decodifica con el encoding de la respuesta para no perder
  caracteres como `Nº`.
- Con la sesión vencida, ambos endpoints y `submitPDF2.php` responden
  **HTTP 500** con `<script>parent.location = '.../expiro_la_session.php';</script>`.
  Por eso la autenticación se verifica sobre el cuerpo antes de
  `raise_for_status()`; de lo contrario se devolvía 502 en lugar de limpiar la
  sesión y redirigir al login. Probado con un token realmente vencido: las
  vistas nuevas devuelven 401 JSON o 302 al login y limpian `siped_cookies`.
- `submitPDF2.php` con sesión activa y una búsqueda acotada
  (`id_localidad=18`, `nro_expediente=1`, `anio=2025`) responde HTTP 200,
  `application/pdf`, `%PDF-1.7` desde el offset 0 y
  `Content-Disposition: attachment; filename=...`; la vista
  `siped:listado_publico` devuelve 200 `application/pdf` inline con
  `listado.pdf`.

## Queda para el builder

- Definir detalle de estilos del combobox para selects de catálogo (Abogado
  tiene ~1000 opciones) y verificar rendimiento/UX.
- Respetar los cambios no relacionados ya presentes en el working tree.
