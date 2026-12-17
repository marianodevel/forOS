"""Pruebas del dashboard general: causas recientes y pendientes del tablero."""

from __future__ import annotations

from datetime import date
from http import HTTPStatus

import pytest
from django.urls import reverse

from foros.core.constants import ColorTablero
from foros.core.constants import TipoCausa
from foros.core.models import Causa
from foros.core.models import CeldaTablero

pytestmark = pytest.mark.django_db

LIMITE_RECIENTES = 8
LIMITE_PENDIENTES = 6


def _causa(
    numero: str,
    fecha: date | None = None,
    *,
    inactiva_tablero: bool = False,
) -> Causa:
    return Causa.objects.create(
        tipo=TipoCausa.JUDICIAL,
        numero=numero,
        caratula=f"CARATULA {numero}",
        fecha_ult_mov=fecha,
        inactiva_tablero=inactiva_tablero,
    )


def test_anonimo_es_redirigido_al_login(client) -> None:
    respuesta = client.get(reverse("dashboard"))

    assert respuesta.status_code == HTTPStatus.FOUND
    assert reverse("account_login") in respuesta["Location"]


def test_dashboard_muestra_las_causas_recientes(client, user) -> None:
    _causa("10855/2026", date(2026, 12, 4))
    client.force_login(user)

    respuesta = client.get(reverse("dashboard"))

    assert respuesta.status_code == HTTPStatus.OK
    numeros = [causa.numero for causa in respuesta.context["causas_recientes"]]
    assert numeros == ["10855/2026"]
    assert "10855/2026" in respuesta.content.decode()


def test_dashboard_ordena_por_fecha_y_deja_las_sin_fecha_al_final(
    client,
    user,
) -> None:
    _causa("sin-fecha", None)
    _causa("vieja", date(2026, 1, 1))
    _causa("nueva", date(2026, 12, 4))
    client.force_login(user)

    respuesta = client.get(reverse("dashboard"))

    numeros = [causa.numero for causa in respuesta.context["causas_recientes"]]
    assert numeros == ["nueva", "vieja", "sin-fecha"]


def test_dashboard_muestra_ocho_y_cuenta_todas(client, user) -> None:
    cantidad = 10
    for dia in range(1, cantidad + 1):
        _causa(f"{dia:02d}/2026", date(2026, 1, dia))
    client.force_login(user)

    respuesta = client.get(reverse("dashboard"))

    assert len(respuesta.context["causas_recientes"]) == LIMITE_RECIENTES
    assert respuesta.context["total_causas"] == cantidad


def test_dashboard_sin_causas_muestra_el_placeholder(client, user) -> None:
    client.force_login(user)

    respuesta = client.get(reverse("dashboard"))

    assert "Todavía no hay causas cargadas." in respuesta.content.decode()
    assert respuesta.context["total_causas"] == 0


def test_dashboard_enlaza_ver_todas_con_el_listado_de_causas(client, user) -> None:
    _causa("10855/2026", date(2026, 12, 4))
    client.force_login(user)

    contenido = client.get(reverse("dashboard")).content.decode()

    assert f'href="{reverse("core:causa_lista")}" class="f-link"' in contenido
    assert "Ver todas" in contenido


def test_dashboard_muestra_hasta_seis_pendientes_rojos(client, user) -> None:
    causa = _causa("10855/2026", date(2026, 12, 4))
    for indice in range(LIMITE_PENDIENTES + 1):
        CeldaTablero.objects.create(
            causa=causa,
            titulo=f"Pendiente {indice}",
            color=ColorTablero.ROJO,
            fecha=date(2026, 12, indice + 1),
        )
    client.force_login(user)

    respuesta = client.get(reverse("dashboard"))

    assert len(respuesta.context["pendientes_tablero"]) == LIMITE_PENDIENTES
    assert respuesta.context["total_pendientes_tablero"] == LIMITE_PENDIENTES + 1


def test_dashboard_no_cuenta_pendientes_resueltos_ni_causas_inactivas(
    client,
    user,
) -> None:
    causa = _causa("10855/2026", date(2026, 12, 4))
    causa_inactiva = _causa("999/2026", date(2026, 12, 5), inactiva_tablero=True)
    CeldaTablero.objects.create(
        causa=causa,
        titulo="Resuelto",
        color=ColorTablero.VERDE,
    )
    CeldaTablero.objects.create(
        causa=causa_inactiva,
        titulo="De causa archivada",
        color=ColorTablero.ROJO,
    )
    client.force_login(user)

    respuesta = client.get(reverse("dashboard"))

    assert respuesta.context["pendientes_tablero"] == []
    assert respuesta.context["total_pendientes_tablero"] == 0
