---
name: foros
description: Sistema de gestión de estudios jurídicos Open Source
colors:
  primary: "#4c6d96"
  primary-hover: "#3d5a7e"
  primary-accent: "#5e81ac"
  primary-dark: "#88c0d0"
  navbar-dark: "#2e3440"
  navbar-dark-mode: "#242933"
  surface-canvas: "#eceff4"
  surface-base: "#ffffff"
  surface-subtle: "#e5e9f0"
  surface-muted: "#d8dee9"
  border-default: "#d8dee9"
  text-primary: "#2e3440"
  text-muted: "#4c566a"
  dark-surface-canvas: "#2e3440"
  dark-surface-base: "#3b4252"
  dark-surface-subtle: "#434c5e"
  dark-border-default: "#4c566a"
  dark-border-control: "#6e7d99"
  dark-text-primary: "#eceff4"
  dark-text-muted: "#b8c3d6"
  state-pending: "#bf616a"
  state-pending-solid: "#a8424c"
  state-pending-bg: "#fdf2f3"
  state-done: "#4f7742"
  state-done-bg: "#f3f8ef"
  state-waiting: "#5e81ac"
  state-waiting-bg: "#eff4f9"
  state-archived: "#4c566a"
  state-archived-bg: "#e5e9f0"
  state-warning-bg: "#fdf3d7"
  state-warning-text: "#5c4510"
  state-warning-border: "#dec37a"
  novedad-bg: "#fdf8ec"
  novedad-border: "#e6d4a5"
  dark-state-warning-bg: "#463d2d"
  dark-state-warning-text: "#f4e2b8"
  dark-state-warning-border: "#9e8453"
  dark-novedad-bg: "#42392b"
  dark-novedad-border: "#8f7748"
typography:
  display:
    fontFamily: "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.25
  list:
    fontFamily: "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
  body:
    fontFamily: "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  title:
    fontFamily: "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  label:
    fontFamily: "'IBM Plex Mono', ui-monospace, monospace"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.2
rounded:
  sm: "0.375rem"
  md: "0.5rem"
spacing:
  xs: "0.375rem"
  sm: "0.5rem"
  md: "0.75rem"
  lg: "1rem"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.surface-base}"
    rounded: "{rounded.sm}"
    padding: "0.25rem 0.5rem"
  celda-card:
    backgroundColor: "{colors.surface-base}"
    textColor: "{colors.text-primary}"
    rounded: "{rounded.sm}"
    padding: "0.75rem 0.875rem"
---

# Design System: foros

## Overview
**Creative North Star: "Mesa de Trabajo Jurídica"**

La interfaz de **foros** está diseñada para operación diaria intensa en estudios jurídicos: densa, funcional y con foco absoluto en lectura rápida y acción directa. Se apoya en Bootstrap 5.3.2 y Bootstrap Icons, priorizando familiaridad, consistencia y cero ornamentos innecesarios.

**Key Characteristics:**
- Jerarquía clara mediante tipografía sans-serif del sistema y capas tonales neutras.
- Semántica de color reservada exclusivamente para acciones primarias y estados operativos.
- Vistas de alta densidad (como el Tablero Master-Detail) pensadas para manejar decenas de causas sin fricción.

## Colors
Paleta **Nord** completa con soporte dual **Nord Light (Snow Storm)** y **Nord Dark (Polar Night + Frost + Aurora)**. El tema sigue la preferencia del sistema (`prefers-color-scheme`) por defecto y ofrece un selector de dos estados en la barra de navegación (`#btnTemaForos`) que sincroniza `<meta name="color-scheme">`, `data-bs-theme` en `<html>` y `localStorage["color-scheme"]` (sin FOUC gracias a un script inline síncrono en `<head>`).

### Nord Light (Snow Storm)
- **Frost Azul (`#4c6d96` texto/primario, `--nord10` / `#5e81ac` bordes y acentos gráficos)**: `#4c6d96` garantiza contraste WCAG AA ≥ 4.5:1 en botones, enlaces y texto pequeño sobre fondos claros; `--nord10` (`#5e81ac`) se reserva para bordes y detalles gráficos ≥ 3:1.
- **Papel Base (`#ffffff`)**: Superficie principal de lectura, paneles y modales.
- **Canvas (`--nord6` / `#eceff4`)**: Fondo general del documento.
- **Superficie Auxiliar (`--nord5` / `#e5e9f0`)**: Cabeceras de panel, encabezados de tabla e índice lateral.
- **Superficie Inactiva (`--nord4` / `#d8dee9`)**: Causas inactivas y bordes estructurales.
- **Texto Primario (`--nord0` / `#2e3440`) y Muted (`--nord3` / `#4c566a`)**: Contraste ≥ 4.5:1 sobre fondos claros.

### Nord Dark (Polar Night + Frost)
- **Frost Celeste (`--nord8` / `#88c0d0`)**: Acción primaria, enlaces y foco; los botones `.btn-primary` usan texto `#2e3440` (`--nord0`) para garantizar contraste WCAG AA.
- **Canvas (`--nord0` / `#2e3440`)**: Fondo general del documento e inputs.
- **Superficie Base (`--nord1` / `#3b4252`)**: Tarjetas, paneles principales, modales y menús desplegables (filas pares `#343b49`).
- **Superficie Auxiliar (`--nord2` / `#434c5e`)**: Cabeceras de tabla, card headers, hover y badges neutros.
- **Navbar Oscura (`#242933`)**: Barra superior con borde inferior `#88c0d0`.
- **Bordes (`--nord3` / `#4c566a` estructural, `#6e7d99` en controles)**: Contraste ≥ 3:1 para límites de inputs y switches.
- **Texto Primario (`--nord6` / `#eceff4`) y Muted (`#b8c3d6`)**: Contraste ≥ 4.5:1 sobre Polar Night.

### Semantic States (Tablero)
- **Pendiente (`rojo`)**: Claro `#58151c` sobre `#fdf2f3` (borde `#e8b8bd`, punto `#bf616a`) · Oscuro `#f6d0d4` sobre `#432d35` (borde `#9e545c`, punto `#d06f79`).
- **Completado (`verde`)**: Claro `#0f5132` sobre `#f3f8ef` (borde `#c5d9b6`, punto `#4f7742`) · Oscuro `#dcebd1` sobre `#2f3e34` (borde `#6f8c60`, punto `#a3be8c`).
- **Esperando actividad externa (`azul`)**: Claro `#084298` sobre `#eff4f9` (borde `#bfd1e5`, punto `#5e81ac`) · Oscuro `#d3e5f6` sobre `#2c3a4c` (borde `#5e81ac`, punto `#88c0d0`).
- **Desactivado o archivado (`gris`)**: Claro `#41464b` sobre `#e5e9f0` (borde `#d8dee9`, punto `#4c566a`) · Oscuro `#d8dee9` sobre `#3f4758` (borde `#5c677d`, punto `#8b96ab`).

## Typography
**Body / UI Fonts:** `'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif` y `'IBM Plex Mono'` para códigos y fechas numéricas.

### Hierarchy
- **Title** (`1.25rem`, weight `600`, line-height `1.3`): Encabezados de sección y causa seleccionada.
- **Body** (`1rem` / `0.875rem` en listas, weight `400`, line-height `1.5`): Descripciones, formularios y contenido principal.
- **Label / Metadata** (`0.75rem`, weight `500`): Números de expediente, fechas (`tabular-nums`) y badges.

## Layout
- **Contenedor principal:** `container` por defecto en vistas de lectura/formulario; `container-fluid` (vía `{% block main_class %}`) en el Tablero Master-Detail (`tablero.css`) y SIPED escritorio.
- **Navegación principal:** `Resumen`, `Tablero`, `Causas`, `Agenda`, `Contactos`, `SIPED` en el nivel superior, y usuario activo + selector de tema + `Salir` a la derecha.
- **Tablero Master-Detail:** Grid de 2 columnas (`330px 1fr`, `gap: 1rem`) con altura acotada al viewport (`calc(100vh - 130px)`) y scroll independiente en índice y panel principal; colapsa a 1 columna debajo de `992px`. Sincroniza la causa seleccionada vía `?causa=<pk>` en la URL además de `localStorage`.

## Elevation & Depth
Capas tonales suaves (`#ffffff` sobre `#eceff4` en claro; `#3b4252` sobre `#2e3440` en oscuro) con sombras mínimas solo en tarjetas interactivas y menús desplegables:
- **Card resting:** `0 1px 2px rgba(46, 52, 64, 0.06)` (oscuro `0 1px 3px rgba(0, 0, 0, 0.28)`)
- **Card hover:** `0 4px 10px rgba(46, 52, 64, 0.12)` (oscuro `0 4px 12px rgba(0, 0, 0, 0.38)`)

## Shapes
- **Bordes:** `1px solid var(--foros-border-default)` para estructura; `0.5rem` en paneles contenedores y `0.375rem` en tarjetas, botones, diálogos (`<dialog id="foros-confirm-dialog">`) e inputs.
- Sin barras laterales gruesas en tarjetas redondeadas: el estado se comunica con tintado completo suave, borde fino, punto indicador (`9px`) y etiqueta textual de estado (WCAG 1.4.1).

## Components
- **Botones:** Bootstrap `btn-sm` para barras de herramientas y acciones en panel; `btn-primary` reservado para la acción principal de cada vista.
- **Tarjetas de celda (`.celda-card`):** Tintado semántico completo + punto y etiqueta de estado + título + fecha en `tabular-nums`; clic abre modal de detalle/edición y soporta drag & drop + controles accesibles por teclado (`↑`/`↓`).
- **Ítems de índice (`.causa-item`):** Fondo `--foros-surface-base`, borde `--foros-primary` y `aria-current="true"` al seleccionar (`.active`), badge de pendientes reales (`.badge-pendientes-nord` solo para celdas pendientes), soporte drag & drop y navegación con flechas `↑`/`↓`.

## Do's and Don'ts
- **Do:** Usar `tabular-nums` en fechas y contadores; mantener mensajes y etiquetas en español.
- **Don't:** No agregar animaciones decorativas ni barras laterales gruesas de color en tarjetas redondeadas.
