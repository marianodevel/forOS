from __future__ import annotations

from http import HTTPStatus

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_inicio_autenticado_redirige_al_dashboard(client, user) -> None:
    client.force_login(user)

    respuesta = client.get(reverse("home"))

    assert respuesta.status_code == HTTPStatus.FOUND
    assert respuesta["Location"] == reverse("dashboard")


def test_inicio_anonimo_muestra_portada_con_ingreso(client) -> None:
    respuesta = client.get(reverse("home"))

    assert respuesta.status_code == HTTPStatus.OK
    contenido = respuesta.content.decode()
    assert reverse("account_login") in contenido
    assert "Ingresar" in contenido


def test_navbar_incluye_tablero_y_selector_tema_claro_oscuro(client, user) -> None:
    client.force_login(user)

    respuesta = client.get(reverse("dashboard"))

    contenido = respuesta.content.decode()
    assert '<meta name="color-scheme" content="light dark"' in contenido
    assert 'id="btnTemaForos"' in contenido
    assert 'id="foros-confirm-dialog"' in contenido
    assert reverse("core:tablero_causas") in contenido
    assert "Resumen" in contenido
    assert "Modo oscuro" in contenido
    assert "Modo claro" in contenido
