from __future__ import annotations

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_inicio_enlaza_las_secciones_nuevas(client, user) -> None:
    client.force_login(user)

    respuesta = client.get(reverse("home"))

    contenido = respuesta.content.decode()
    assert reverse("core:causa_lista") in contenido
    assert reverse("contactos:lista") in contenido
    assert "Ver causas" in contenido
    assert "Ver contactos" in contenido


def test_inicio_enlaza_la_agenda(client, user) -> None:
    client.force_login(user)

    respuesta = client.get(reverse("home"))

    contenido = respuesta.content.decode()
    assert reverse("agenda:lista") in contenido
    assert "Ver agenda" in contenido


def test_selector_tema_claro_oscuro_en_navbar(client, user) -> None:
    client.force_login(user)

    respuesta = client.get(reverse("home"))

    contenido = respuesta.content.decode()
    assert '<meta name="color-scheme" content="light dark"' in contenido
    assert 'id="btnTemaForos"' in contenido
    assert "Cambiar a modo oscuro" in contenido
    assert "Cambiar a modo claro" in contenido
