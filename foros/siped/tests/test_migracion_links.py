"""Pruebas de la migración que repara los enlaces de detalle público."""

from __future__ import annotations

import importlib

import pytest
from django.apps import apps

from foros.siped.models import Expediente

pytestmark = pytest.mark.django_db

migracion = importlib.import_module(
    "foros.siped.migrations.0010_reparar_link_detalle_publico",
)

URL_CORRECTA = (
    "https://intranet.jussantacruz.gob.ar/siped/expediente/buscar/"
    "DetalleExpediente.php?id=250099"
)
URL_DUPLICADA = (
    "https://intranet.jussantacruz.gob.ar/siped/expediente/expediente/"
    "expediente/buscar/DetalleExpediente.php?id=250099"
)


def _expediente(link: str, origen: str = "BUSQUEDA_AVANZADA") -> Expediente:
    return Expediente.objects.create(
        usuario_asignado="20288216828",
        numero_expediente="32418/2026",
        caratula="CARATULA",
        link_detalle=link,
        origen=origen,
    )


def test_repara_la_ruta_con_segmentos_duplicados() -> None:
    expediente = _expediente(URL_DUPLICADA)

    migracion.reparar_links(apps, None)

    expediente.refresh_from_db()
    assert expediente.link_detalle == URL_CORRECTA


def test_repara_la_ruta_con_un_solo_segmento_de_mas() -> None:
    expediente = _expediente(
        URL_DUPLICADA.replace(
            "/expediente/expediente/expediente/",
            "/expediente/expediente/",
        ),
    )

    migracion.reparar_links(apps, None)

    expediente.refresh_from_db()
    assert expediente.link_detalle == URL_CORRECTA


def test_no_toca_los_enlaces_correctos() -> None:
    expediente = _expediente(URL_CORRECTA)

    migracion.reparar_links(apps, None)

    expediente.refresh_from_db()
    assert expediente.link_detalle == URL_CORRECTA


def test_no_toca_los_expedientes_privados_con_ventana_de_impresion() -> None:
    link_privado = (
        "https://intranet.jussantacruz.gob.ar/siped/html/"
        "ventanaImprimir_buscar.php?link=../expediente/buscar/"
        "DetalleExpediente.php?id=99&frm=abogado"
    )
    expediente = _expediente(link_privado, origen="PRIVADO")

    migracion.reparar_links(apps, None)

    expediente.refresh_from_db()
    assert expediente.link_detalle == link_privado


def test_revierte_la_reparacion_en_las_busquedas_avanzadas() -> None:
    expediente = _expediente(URL_DUPLICADA)
    migracion.reparar_links(apps, None)

    migracion.reintroducir_links_duplicados(apps, None)

    expediente.refresh_from_db()
    assert expediente.link_detalle == URL_DUPLICADA
