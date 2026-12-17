"""Pruebas de paridad de la búsqueda pública SIPED."""

from __future__ import annotations

from datetime import date
from http import HTTPStatus
from unittest.mock import Mock
from unittest.mock import patch

import pytest
import requests
from django.core.files.base import ContentFile
from django.urls import reverse

from foros.siped import scraper_tasks
from foros.siped import session_manager
from foros.siped.catalogos.abogados import ABOGADOS
from foros.siped.forms import BusquedaAvanzadaForm
from foros.siped.models import DocumentoAdjunto
from foros.siped.models import Expediente
from foros.siped.parsers import parsear_opciones_secretarias

pytestmark = pytest.mark.django_db


def _respuesta(
    contenido: bytes | str = "",
    *,
    url: str = "https://intranet.jussantacruz.gob.ar/siped/expediente/buscar/submit.php",
    content_type: str = "text/html; charset=UTF-8",
):
    respuesta = Mock()
    encoding = "utf-8"
    if "charset=" in content_type.lower():
        encoding = (
            content_type.lower()
            .split("charset=", 1)[1]
            .split(";", 1)[0]
            .strip()
            .strip("\"'")
            or "utf-8"
        )
    if isinstance(contenido, bytes):
        respuesta.content = contenido
        respuesta.text = contenido.decode(encoding, errors="replace")
    else:
        respuesta.content = contenido.encode(encoding)
        respuesta.text = contenido
    respuesta.encoding = encoding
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
            <tr>
              <th>Expediente</th><th>Caratula</th><th>Partes</th><th>Estado</th>
              <th>Ult. mov.</th><th>Localidad</th><th>Dependencia</th>
              <th>Secretaria</th>
            </tr>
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
        lista_vacia = (
            '<table class="table-striped"><tr><th>Expediente</th></tr></table>'
        )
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

        assert respuesta.status_code == HTTPStatus.OK
        filtros = delay.call_args.kwargs["filtros"]
        assert filtros["id_abogado"] == "2"
        assert filtros["txt_abogado"] == ABOGADOS["2"]
        assert filtros["abogado"] == ABOGADOS["2"]
        assert filtros["ordenar_por"] == "exp_anio"
        assert filtros["orden"] == "DESC"
        assert filtros["filtro_archivados"] == "excluir_archivados"


LOGIN_HTML = """
<html><body>
  <form action="/servicios/controli2.php" method="post">
    <input name="usuario" type="text">
    <input name="pass" type="password">
    <button type="submit">Ingresar</button>
  </form>
</body></html>
"""


@pytest.fixture
def cliente(client, db):
    session = client.session
    session["siped_cookies"] = {"PHPSESSID": "cookie"}
    session["siped_username"] = "abogado"
    session.save()
    return client


class TestSecretarias:
    def test_parsear_opciones_ignora_vacias_y_normaliza_espacios(self) -> None:
        html = """
        <select name="id_secretaria">
          <option value="">Seleccione...</option>
          <option value="12">  SECRETARIA   CIVIL  </option>
          <option value="13">SECRETARIA PENAL</option>
        </select>
        """
        assert parsear_opciones_secretarias(html) == [
            {"value": "12", "label": "SECRETARIA CIVIL"},
            {"value": "13", "label": "SECRETARIA PENAL"},
        ]

    def test_parsear_opciones_sin_select_usa_options_sueltos(self) -> None:
        html = '<option value="7">SECRETARIA UNO</option>'

        assert parsear_opciones_secretarias(html) == [
            {"value": "7", "label": "SECRETARIA UNO"},
        ]

    def test_fragmento_secretarias_sin_dependencia_devuelve_vacio(
        self,
        cliente,
    ) -> None:
        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
        ) as crear:
            respuesta = cliente.get(reverse("siped:fragmento_secretarias"))

        assert respuesta.status_code == HTTPStatus.OK
        assert respuesta.json() == {"opciones": []}
        crear.assert_not_called()

    def test_fragmento_secretarias_consulta_intranet(
        self,
        cliente,
    ) -> None:
        html = (
            b'<select name="id_secretaria">'
            b'<option value=""></option>'
            b'<option value="12">SECRETARIA CIVIL</option>'
            b"</select>"
        )
        sesion = _sesion_falsa(_respuesta(html))

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ) as crear:
            respuesta = cliente.get(
                reverse("siped:fragmento_secretarias"),
                {"id_dependencia": "9"},
            )

        assert respuesta.status_code == HTTPStatus.OK
        assert respuesta.json() == {
            "opciones": [{"value": "12", "label": "SECRETARIA CIVIL"}],
        }
        crear.assert_called_once_with({"PHPSESSID": "cookie"})
        url = sesion.get.call_args.args[0]
        assert url.endswith("/siped/expediente/buscar/secretaria.php")
        assert sesion.get.call_args.kwargs["params"] == {"DEP_id": "9"}

    def test_fragmento_secretarias_decodifica_iso_8859_1(self, cliente) -> None:
        html = (
            '<select name="id_secretaria"><option value="1">'
            "SECRETARÍA ÚNICA</option></select>"
        ).encode("iso-8859-1")
        sesion = _sesion_falsa(
            _respuesta(html, content_type="text/html; charset=iso-8859-1"),
        )

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:fragmento_secretarias"),
                {"id_dependencia": "9"},
            )

        assert respuesta.json()["opciones"][0]["label"] == "SECRETARÍA ÚNICA"

    def test_fragmento_secretarias_sesion_expirada(self, cliente) -> None:
        sesion = _sesion_falsa(_respuesta(LOGIN_HTML))

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:fragmento_secretarias"),
                {"id_dependencia": "9"},
            )

        assert respuesta.status_code == HTTPStatus.UNAUTHORIZED
        assert "error" in respuesta.json()
        assert "siped_cookies" not in cliente.session

    def test_fragmento_secretarias_detecta_redireccion_expirada(
        self,
        cliente,
    ) -> None:
        html = (
            "<script>parent.location = "
            "'https://intranet.jussantacruz.gob.ar/siped/expiro_la_session.php';"
            "</script>"
        )
        sesion = _sesion_falsa(_respuesta(html))

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:fragmento_secretarias"),
                {"id_dependencia": "9"},
            )

        assert respuesta.status_code == HTTPStatus.UNAUTHORIZED
        assert "siped_cookies" not in cliente.session

    def test_fragmento_secretarias_detecta_expiro_http_500(
        self,
        cliente,
    ) -> None:
        html = (
            "<script>parent.location = "
            "'https://intranet.jussantacruz.gob.ar/siped/expiro_la_session.php';"
            "</script>"
        )
        respuesta_intranet = _respuesta(html)
        respuesta_intranet.status_code = 500
        respuesta_intranet.raise_for_status.side_effect = requests.HTTPError(
            response=respuesta_intranet,
        )
        sesion = _sesion_falsa(respuesta_intranet)

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:fragmento_secretarias"),
                {"id_dependencia": "9"},
            )

        assert respuesta.status_code == HTTPStatus.UNAUTHORIZED
        assert respuesta.json()["sesion_expirada"] is True
        assert "siped_cookies" not in cliente.session

    def test_detecta_expiro_la_session_como_sesion_vencida(self) -> None:
        html = (
            "<script>parent.location = "
            "'https://intranet.jussantacruz.gob.ar/siped/expiro_la_session.php';"
            "</script>"
        )
        assert session_manager.es_pagina_login(_respuesta(html))

    def test_fragmento_secretarias_error_de_red(self, cliente) -> None:
        sesion = _sesion_falsa()
        sesion.get.side_effect = requests.ConnectionError("sin red")

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:fragmento_secretarias"),
                {"id_dependencia": "9"},
            )

        assert respuesta.status_code == HTTPStatus.BAD_GATEWAY
        assert "error" in respuesta.json()


class TestDependencias:
    def test_fragmento_dependencias_sin_localidad_devuelve_vacio(
        self,
        cliente,
    ) -> None:
        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
        ) as crear:
            respuesta = cliente.get(reverse("siped:fragmento_dependencias"))

        assert respuesta.status_code == HTTPStatus.OK
        assert respuesta.json() == {"opciones": []}
        crear.assert_not_called()

    def test_fragmento_dependencias_consulta_intranet(
        self,
        cliente,
    ) -> None:
        html = (
            b'<select name="id_dependencia">'
            b'<option value=""></option>'
            b'<option value="18">JUZGADO DE PRIMERA INSTANCIA DE LA FAMILIA</option>'
            b"</select>"
        )
        sesion = _sesion_falsa(_respuesta(html))

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ) as crear:
            respuesta = cliente.get(
                reverse("siped:fragmento_dependencias"),
                {"id_localidad": "18"},
            )

        assert respuesta.status_code == HTTPStatus.OK
        assert respuesta.json() == {
            "opciones": [
                {
                    "value": "18",
                    "label": "JUZGADO DE PRIMERA INSTANCIA DE LA FAMILIA",
                },
            ],
        }
        crear.assert_called_once_with({"PHPSESSID": "cookie"})
        url = sesion.get.call_args.args[0]
        assert url.endswith("/siped/expediente/buscar/dependencia.php")
        assert sesion.get.call_args.kwargs["params"] == {"DEP_id": "18"}

    def test_fragmento_dependencias_decodifica_utf8(self, cliente) -> None:
        html = (
            '<select name="id_dependencia"><option value="134">'
            "JUZGADO DE PRIMERA INSTANCIA DE FAMILIA Nº 3</option></select>"
        )
        sesion = _sesion_falsa(_respuesta(html))

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:fragmento_dependencias"),
                {"id_localidad": "18"},
            )

        assert (
            respuesta.json()["opciones"][0]["label"]
            == "JUZGADO DE PRIMERA INSTANCIA DE FAMILIA Nº 3"
        )

    def test_fragmento_dependencias_sesion_expirada(self, cliente) -> None:
        sesion = _sesion_falsa(_respuesta(LOGIN_HTML))

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:fragmento_dependencias"),
                {"id_localidad": "18"},
            )

        assert respuesta.status_code == HTTPStatus.UNAUTHORIZED
        assert "error" in respuesta.json()
        assert "siped_cookies" not in cliente.session

    def test_fragmento_dependencias_error_de_red(self, cliente) -> None:
        sesion = _sesion_falsa()
        sesion.get.side_effect = requests.ConnectionError("sin red")

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:fragmento_dependencias"),
                {"id_localidad": "18"},
            )

        assert respuesta.status_code == HTTPStatus.BAD_GATEWAY
        assert "error" in respuesta.json()


class TestListadoPublico:
    def test_listado_publico_envia_filtros_y_devuelve_pdf(self, cliente) -> None:
        sesion = _sesion_falsa(
            _respuesta(
                b"%PDF-1.4 listado",
                url="https://intranet.jussantacruz.gob.ar/siped/expediente/buscar/submitPDF2.php",
                content_type="application/pdf",
            ),
        )

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(
                reverse("siped:listado_publico"),
                {
                    "abogado": "2",
                    "id_secretaria": "12",
                    "id_localidad": "18",
                    "id_dependencia": "9",
                    "fecha_alta_dia_desde": "5",
                    "fecha_alta_mes_desde": "3",
                    "fecha_alta_anio_desde": "2024",
                    "filtro_archivados": "solo_archivados",
                    "organismo_origen": "2",
                    "ordenar_por": "exp_fecha_alta",
                    "orden": "DESC",
                },
            )

        assert respuesta.status_code == HTTPStatus.OK
        assert respuesta["Content-Type"] == "application/pdf"
        assert "inline" in respuesta["Content-Disposition"]
        assert respuesta.content == b"%PDF-1.4 listado"

        url = sesion.get.call_args.args[0]
        params = sesion.get.call_args.kwargs["params"]
        assert url.endswith("/siped/expediente/buscar/submitPDF2.php")
        assert params["id_secretaria"] == "12"
        assert params["id_localidad"] == "18"
        assert params["id_dependencia"] == "9"
        assert params["id_abogado"] == "2"
        assert params["txt_abogado"] == ABOGADOS["2"]
        assert params["abogado"] == ABOGADOS["2"]
        assert params["fecha_alta_dia_desde"] == "5"
        assert params["fecha_alta_mes_desde"] == "3"
        assert params["fecha_alta_anio_desde"] == "2024"
        assert params["filtro_archivados"] == "solo_archivados"
        assert params["organismo_origen"] == "2"
        assert params["ordenar_por"] == "exp_fecha_alta"
        assert params["orden"] == "DESC"

    def test_listado_publico_sesion_expirada_redirige_al_login(
        self,
        cliente,
    ) -> None:
        sesion = _sesion_falsa(_respuesta(LOGIN_HTML))

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(reverse("siped:listado_publico"))

        assert respuesta.status_code == HTTPStatus.FOUND
        assert respuesta.url == reverse("siped:login")
        assert "siped_cookies" not in cliente.session

    def test_listado_publico_expiro_http_500_redirige_al_login(
        self,
        cliente,
    ) -> None:
        html = (
            "<script>parent.location = "
            "'https://intranet.jussantacruz.gob.ar/siped/expiro_la_session.php';"
            "</script>"
        )
        respuesta_intranet = _respuesta(html)
        respuesta_intranet.status_code = 500
        respuesta_intranet.raise_for_status.side_effect = requests.HTTPError(
            response=respuesta_intranet,
        )
        sesion = _sesion_falsa(respuesta_intranet)

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(reverse("siped:listado_publico"))

        assert respuesta.status_code == HTTPStatus.FOUND
        assert respuesta.url == reverse("siped:login")
        assert "siped_cookies" not in cliente.session

    def test_listado_publico_sin_pdf_devuelve_error(
        self,
        cliente,
    ) -> None:
        sesion = _sesion_falsa(
            _respuesta("<html><body>Error de la intranet</body></html>"),
        )

        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
            return_value=sesion,
        ):
            respuesta = cliente.get(reverse("siped:listado_publico"))

        assert respuesta.status_code == HTTPStatus.BAD_GATEWAY
        assert "PDF" in respuesta.content.decode()

    def test_listado_publico_parametros_invalidos(self, cliente) -> None:
        with patch(
            "foros.siped.views.session_manager.crear_sesion_con_cookies",
        ) as crear:
            respuesta = cliente.get(
                reverse("siped:listado_publico"),
                {"abogado": "no-existe"},
            )

        assert respuesta.status_code == HTTPStatus.BAD_REQUEST
        crear.assert_not_called()


class TestFormularioPublicoUI:
    def test_sincronizar_renderiza_todos_los_campos_y_buscadores(
        self,
        cliente,
    ) -> None:
        contenido = cliente.get(reverse("siped:sincronizar")).content.decode()

        for fragmento in [
            'name="id_secretaria"',
            'name="juicio"',
            'name="fecha_alta_dia_desde"',
            'name="fecha_alta_mes_hasta"',
            'name="fecha_alta_anio_desde"',
            'name="fecha_alta_anio_hasta"',
            'name="ordenar_por"',
            'name="orden"',
            'name="dnij"',
            'name="apellidoj"',
            'name="nombresj"',
            'value="solo_archivados"',
            'value="excluir_archivados"',
            'value="exp_fecha_alta"',
            'value="loc_nombre"',
            'value="exp_anio"',
            'data-buscador-select="id_localidad"',
            'data-buscador-select="id_abogado"',
            'data-dependencias-url="/siped/fragmento/dependencias/"',
            'data-secretarias-url="/siped/fragmento/secretarias/"',
            reverse("siped:listado_publico"),
            'target="_blank"',
        ]:
            assert fragmento in contenido, fragmento
        assert "onclick=" not in contenido
        assert "onsubmit=" not in contenido


class TestDescargaPublicaPuntual:
    @pytest.fixture
    def expediente_publico(self):
        return Expediente.objects.create(
            usuario_asignado="abogado",
            numero_expediente="PUB/2025",
            caratula="PUBLICO UNO",
            origen="PUBLICO",
            link_detalle="https://intranet/detalle/pub-1",
            dependencia="JUZGADO 1",
            fecha_ult_mov=date(2025, 1, 2),
        )

    def test_publico_usa_combobox_buscable_con_metadatos(
        self,
        cliente,
        expediente_publico,
    ) -> None:
        contenido = cliente.get(reverse("siped:sincronizar")).content.decode()

        assert 'data-buscador-expediente="id_link_detalle_seleccionado"' in contenido
        assert 'id="buscar-expediente-publico"' in contenido
        assert 'for="buscar-expediente-publico"' in contenido
        assert 'role="combobox"' in contenido
        assert 'aria-controls="lista-expedientes-publicos"' in contenido
        assert 'data-numero="PUB/2025"' in contenido
        assert 'data-caratula="PUBLICO UNO"' in contenido
        assert 'data-dependencia="JUZGADO 1"' in contenido
        assert 'data-fecha="02/01/2025"' in contenido
        assert 'id="btn-descargar-pdf-publico"' in contenido

    def test_opciones_busqueda_avanzada_incluye_metadatos(
        self,
        cliente,
        expediente_publico,
    ) -> None:
        contenido = cliente.get(
            reverse("siped:opciones_busqueda_avanzada"),
        ).content.decode()

        assert 'data-numero="PUB/2025"' in contenido
        assert 'data-caratula="PUBLICO UNO"' in contenido
        assert 'data-dependencia="JUZGADO 1"' in contenido
        assert 'data-fecha="02/01/2025"' in contenido
        assert 'id="btn-descargar-pdf-publico"' in contenido
        assert 'hx-swap-oob="outerHTML"' in contenido

    def test_iniciar_descarga_publico_rechaza_link_ajeno(self, cliente) -> None:
        with (
            patch("foros.siped.views._sesion_remota_valida", return_value=True),
            patch("foros.siped.views.descarga_publica_task.delay") as delay,
            patch(
                "foros.siped.views.gestor_tareas.obtener_estado_tarea",
                return_value={"estado": "IDLE", "resultado": ""},
            ),
        ):
            respuesta = cliente.post(
                reverse("siped:iniciar_descarga_publico"),
                {"link_detalle_seleccionado": "https://intranet/detalle/ajeno"},
            )

        assert respuesta.status_code == HTTPStatus.OK
        assert "Debe seleccionar un expediente público válido." in (
            respuesta.content.decode()
        )
        delay.assert_not_called()

    def test_iniciar_descarga_publico_valida_y_encola(
        self,
        cliente,
        expediente_publico,
    ) -> None:
        with (
            patch("foros.siped.views._sesion_remota_valida", return_value=True),
            patch(
                "foros.siped.views.gestor_tareas.obtener_estado_tarea",
                return_value={"estado": "IDLE", "resultado": ""},
            ),
            patch(
                "foros.siped.views.gestor_tareas.obtener_id_tarea",
                return_value=None,
            ),
            patch(
                "foros.siped.views.gestor_tareas.registrar_tarea_iniciada",
            ) as registrar,
            patch("foros.siped.views.descarga_publica_task.delay") as delay,
        ):
            delay.return_value.id = "tarea-pub"
            respuesta = cliente.post(
                reverse("siped:iniciar_descarga_publico"),
                {
                    "link_detalle_seleccionado": "https://intranet/detalle/pub-1",
                },
            )

        assert respuesta.status_code == HTTPStatus.OK
        assert "Iniciando descarga pública" in respuesta.content.decode()
        delay.assert_called_once_with(
            cookies={"PHPSESSID": "cookie"},
            link_detalle="https://intranet/detalle/pub-1",
            username="abogado",
        )
        registrar.assert_called_once_with("abogado", "descarga_publica", "tarea-pub")

    def test_publico_muestra_documentos_descargados_con_opcion_de_descarga(
        self,
        cliente,
        expediente_publico,
    ) -> None:
        DocumentoAdjunto.objects.create(
            expediente=expediente_publico,
            nombre_original="pub_PUB-2025_consolidado.pdf",
            es_consolidado=True,
        )

        contenido = cliente.get(reverse("siped:sincronizar")).content.decode()

        assert 'id="contenedor-lista-pdfs-publicos"' in contenido
        assert reverse("siped:fragmento_pdfs_publicos") in contenido
        assert "pub_PUB-2025_consolidado.pdf" in contenido
        assert (
            reverse(
                "siped:descargar_archivo",
                args=["documentos", "pub_PUB-2025_consolidado.pdf"],
            )
            in contenido
        )

    def test_fragmento_pdfs_publicos_solo_lista_consolidados_publicos(
        self,
        cliente,
        expediente_publico,
    ) -> None:
        privado = Expediente.objects.create(
            usuario_asignado="abogado",
            numero_expediente="123/2024",
            caratula="PRIVADO UNO",
            origen="PRIVADO",
        )
        DocumentoAdjunto.objects.create(
            expediente=expediente_publico,
            nombre_original="pub_PUB-2025_consolidado.pdf",
            es_consolidado=True,
        )
        DocumentoAdjunto.objects.create(
            expediente=expediente_publico,
            nombre_original="suelto.pdf",
            es_consolidado=False,
        )
        DocumentoAdjunto.objects.create(
            expediente=privado,
            nombre_original="123-2024_consolidado.pdf",
            es_consolidado=True,
        )

        respuesta = cliente.get(reverse("siped:fragmento_pdfs_publicos"))
        contenido = respuesta.content.decode()

        assert respuesta.status_code == HTTPStatus.OK
        assert "pub_PUB-2025_consolidado.pdf" in contenido
        assert reverse(
            "siped:descargar_archivo",
            args=["documentos", "pub_PUB-2025_consolidado.pdf"],
        ) in contenido
        assert "123-2024_consolidado.pdf" not in contenido
        assert "suelto.pdf" not in contenido

    def test_descargar_archivo_publico_consolidado(
        self,
        cliente,
        expediente_publico,
    ) -> None:
        documento = DocumentoAdjunto(
            expediente=expediente_publico,
            nombre_original="pub_PUB-2025_consolidado.pdf",
            es_consolidado=True,
        )
        documento.archivo.save(
            "pub_PUB-2025_consolidado.pdf",
            ContentFile(b"%PDF-1.4"),
        )

        respuesta = cliente.get(
            reverse(
                "siped:descargar_archivo",
                args=["documentos", "pub_PUB-2025_consolidado.pdf"],
            ),
        )

        assert respuesta.status_code == HTTPStatus.OK
        assert respuesta["Content-Disposition"].startswith("attachment;")
        assert b"".join(respuesta.streaming_content) == b"%PDF-1.4"
