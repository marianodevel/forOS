"""Pruebas de paridad de la búsqueda pública SIPED."""

from __future__ import annotations

from unittest.mock import Mock
from unittest.mock import patch

import pytest
import requests
from django.urls import reverse

from foros.siped import scraper_tasks
from foros.siped.catalogos.abogados import ABOGADOS
from foros.siped.forms import BusquedaAvanzadaForm

pytestmark = pytest.mark.django_db


def _respuesta(
    contenido: bytes | str = "",
    *,
    url: str = "https://intranet.jussantacruz.gob.ar/siped/expediente/buscar/submit.php",
    content_type: str = "text/html; charset=UTF-8",
):
    respuesta = Mock()
    if isinstance(contenido, bytes):
        respuesta.content = contenido
        respuesta.text = contenido.decode("utf-8", errors="replace")
    else:
        respuesta.content = contenido.encode()
        respuesta.text = contenido
    respuesta.url = url
    respuesta.status_code = 200
    respuesta.headers = {"Content-Type": content_type}
    respuesta.history = []
    respuesta.raise_for_status = Mock()
    return respuesta


def _sesion_falsa(respuesta=None):
    session = Mock(spec=requests.Session)
    session.get.return_value = respuesta or _respuesta("")
    return session


class TestFormularioBusquedaAvanzada:
    def test_choices_y_labels_del_formulario_original(self) -> None:
        form = BusquedaAvanzadaForm()

        assert list(form.fields["filtro_archivados"].choices) == [
            ("todos", "Todos"),
            ("solo_archivados", "Solo archivados"),
            ("excluir_archivados", "Excluir archivados"),
        ]
        assert [c[0] for c in form.fields["organismo_origen"].choices] == ["", "1", "2"]
        assert [c[0] for c in form.fields["ordenar_por"].choices] == [
            "",
            "exp_numero",
            "exp_fecha_alta",
            "exp_texto",
            "loc_nombre",
            "dpn_descripcion",
            "exp_anio",
        ]
        assert [c[0] for c in form.fields["orden"].choices] == ["ASC", "DESC"]
        assert list(form.fields["fecha_alta_dia_desde"].choices)[:3] == [
            ("0", ""),
            ("1", "1"),
            ("2", "2"),
        ]
        assert list(form.fields["fecha_alta_mes_desde"].choices)[:3] == [
            ("", ""),
            ("1", "1"),
            ("2", "2"),
        ]

    def test_obtener_filtros_deriva_abogado(self) -> None:
        form = BusquedaAvanzadaForm({"abogado": "2"})

        assert form.is_valid()
        filtros = form.obtener_filtros()

        assert filtros["id_abogado"] == "2"
        assert filtros["txt_abogado"] == ABOGADOS["2"]
        assert filtros["abogado"] == ABOGADOS["2"]

    def test_obtener_filtros_sin_abogado_envia_campos_vacios(self) -> None:
        form = BusquedaAvanzadaForm({})

        assert form.is_valid()
        filtros = form.obtener_filtros()

        assert filtros["id_abogado"] == ""
        assert filtros["txt_abogado"] == ""
        assert filtros["abogado"] == ""


class TestScraperBusquedaPublica:
    def test_reenvia_orden_fechas_secretaria_y_abogado(self) -> None:
        lista_html = """
        <html><body>
          <table class="table-striped">
            <tr><th>Expediente</th><th>Caratula</th><th>Partes</th><th>Estado</th>
                <th>Ult. mov.</th><th>Localidad</th><th>Dependencia</th><th>Secretaria</th></tr>
            <tr>
              <td>123/2024</td><td>PEREZ C GOMEZ</td><td>2</td><td>En letra</td>
              <td>01/02/2024</td><td>Rio Gallegos</td>
              <td>Juzgado 1</td><td>Secretaria 1</td>
            </tr>
          </table>
        </body></html>
        """
        session = _sesion_falsa(_respuesta(lista_html))

        scraper_tasks.raspar_busqueda_parametrizada(
            session,
            {
                "id_secretaria": "12",
                "abogado": ABOGADOS["2"],
                "id_abogado": "2",
                "txt_abogado": ABOGADOS["2"],
                "fecha_alta_dia_desde": "5",
                "fecha_alta_mes_desde": "3",
                "fecha_alta_anio_desde": "2024",
                "fecha_alta_dia_hasta": "9",
                "fecha_alta_mes_hasta": "11",
                "fecha_alta_anio_hasta": "2025",
                "filtro_archivados": "solo_archivados",
                "organismo_origen": "1",
                "ordenar_por": "exp_fecha_alta",
                "orden": "DESC",
            },
        )

        url = session.get.call_args.args[0]
        params = session.get.call_args.kwargs["params"]

        assert url.endswith("/siped/expediente/buscar/submit.php")
        assert params["id_secretaria"] == "12"
        assert params["abogado"] == ABOGADOS["2"]
        assert params["id_abogado"] == "2"
        assert params["txt_abogado"] == ABOGADOS["2"]
        assert params["fecha_alta_dia_desde"] == "5"
        assert params["fecha_alta_mes_desde"] == "3"
        assert params["fecha_alta_anio_desde"] == "2024"
        assert params["fecha_alta_dia_hasta"] == "9"
        assert params["fecha_alta_mes_hasta"] == "11"
        assert params["fecha_alta_anio_hasta"] == "2025"
        assert params["filtro_archivados"] == "solo_archivados"
        assert params["organismo_origen"] == "1"
        assert params["ordenar_por"] == "exp_fecha_alta"
        assert params["orden"] == "DESC"
        assert params["inicio"] == 0

    def test_usa_defaults_originales_cuando_faltan_filtros(self) -> None:
        lista_vacia = '<table class="table-striped"><tr><th>Expediente</th></tr></table>'
        session = _sesion_falsa(_respuesta(lista_vacia))

        with patch("foros.siped.scraper_tasks.time.sleep"):
            scraper_tasks.raspar_busqueda_parametrizada(session, {})

        params = session.get.call_args.kwargs["params"]
        assert params["id_localidad"] == "18"
        assert params["filtro_archivados"] == "todos"
        assert params["organismo_origen"] == "2"
        assert params["ordenar_por"] == "exp_numero"
        assert params["orden"] == "ASC"
        assert params["id_secretaria"] == ""


class TestIniciarBusquedaAvanzada:
    def test_encola_filtros_derivados(self, client, db) -> None:
        session = client.session
        session["siped_cookies"] = {"PHPSESSID": "cookie"}
        session["siped_username"] = "abogado"
        session.save()

        with (
            patch("foros.siped.views._sesion_remota_valida", return_value=True),
            patch(
                "foros.siped.views.gestor_tareas.obtener_estado_tarea",
                return_value={"estado": "IDLE", "resultado": "En espera"},
            ),
            patch(
                "foros.siped.views.gestor_tareas.obtener_id_tarea",
                return_value=None,
            ),
            patch("foros.siped.views.busqueda_avanzada_task.delay") as delay,
            patch("foros.siped.views.gestor_tareas.registrar_tarea_iniciada"),
        ):
            delay.return_value.id = "tarea-1"
            respuesta = client.post(
                reverse("siped:iniciar_busqueda_avanzada"),
                {
                    "abogado": "2",
                    "ordenar_por": "exp_anio",
                    "orden": "DESC",
                    "filtro_archivados": "excluir_archivados",
                },
            )

        assert respuesta.status_code == 200
        filtros = delay.call_args.kwargs["filtros"]
        assert filtros["id_abogado"] == "2"
        assert filtros["txt_abogado"] == ABOGADOS["2"]
        assert filtros["abogado"] == ABOGADOS["2"]
        assert filtros["ordenar_por"] == "exp_anio"
        assert filtros["orden"] == "DESC"
        assert filtros["filtro_archivados"] == "excluir_archivados"
