from contextlib import contextmanager
from unittest.mock import Mock, patch

import requests
from django.test import SimpleTestCase, override_settings

from consultas.services.gemini import GeminiService


@contextmanager
def solicitud_http_simulada(respuesta=None, error=None):
    with patch(
        "requests.sessions.Session.request",
        side_effect=AssertionError("La prueba no debe realizar solicitudes de red."),
    ):
        with patch("consultas.services.gemini.requests.post") as solicitud:
            solicitud.return_value = respuesta
            solicitud.side_effect = error
            yield solicitud


def crear_respuesta(texto="Respuesta sintética de Gemini"):
    respuesta = Mock()
    respuesta.raise_for_status.return_value = None
    respuesta.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": texto}],
                },
            },
        ],
    }
    return respuesta


class PruebasServicioGemini(SimpleTestCase):
    @override_settings(
        GEMINI_API_KEY="clave-sintetica-de-prueba",
        GEMINI_MODEL="modelo-sintetico",
        GEMINI_TIMEOUT_SECONDS=7,
    )
    def test_envia_post_con_modelo_clave_y_timeout_configurados(self):
        with solicitud_http_simulada(respuesta=crear_respuesta()) as solicitud:
            resultado = GeminiService().generate(
                [{"role": "user", "content": "Consulta sintética"}]
            )

        self.assertEqual(resultado, "Respuesta sintética de Gemini")
        solicitud.assert_called_once()
        url = solicitud.call_args.args[0]
        opciones = solicitud.call_args.kwargs
        self.assertIn("modelo-sintetico", url)
        self.assertEqual(
            opciones["headers"]["x-goog-api-key"],
            "clave-sintetica-de-prueba",
        )
        self.assertEqual(opciones["timeout"], 7)
        self.assertEqual(
            opciones["json"]["contents"],
            [
                {
                    "role": "user",
                    "parts": [{"text": "Consulta sintética"}],
                },
            ],
        )

    @override_settings(
        GEMINI_API_KEY="clave-sintetica-de-prueba",
        GEMINI_MODEL="modelo-sintetico",
        GEMINI_TIMEOUT_SECONDS=7,
    )
    def test_convierte_el_historial_y_conserva_su_orden(self):
        historial = [
            {"role": "user", "content": "Consulta inicial"},
            {"role": "assistant", "content": "Respuesta inicial"},
            {"role": "user", "content": "Pregunta de seguimiento"},
        ]

        with solicitud_http_simulada(respuesta=crear_respuesta()) as solicitud:
            GeminiService().generate(historial)

        contenidos = solicitud.call_args.kwargs["json"]["contents"]
        self.assertEqual(
            contenidos,
            [
                {"role": "user", "parts": [{"text": "Consulta inicial"}]},
                {"role": "model", "parts": [{"text": "Respuesta inicial"}]},
                {
                    "role": "user",
                    "parts": [{"text": "Pregunta de seguimiento"}],
                },
            ],
        )

    @override_settings(
        GEMINI_API_KEY="clave-sintetica-de-prueba",
        GEMINI_MODEL="modelo-sintetico",
        GEMINI_TIMEOUT_SECONDS=7,
    )
    def test_normaliza_error_http_sin_exponer_respuesta_cruda(self):
        respuesta = Mock()
        respuesta.raise_for_status.side_effect = requests.HTTPError(
            "detalle interno sintético"
        )

        with solicitud_http_simulada(respuesta=respuesta):
            with self.assertRaises(Exception) as error:
                GeminiService().generate(
                    [{"role": "user", "content": "Consulta sintética"}]
                )

        self.assertNotIsInstance(error.exception, requests.HTTPError)
        self.assertNotIn("detalle interno sintético", str(error.exception))

    @override_settings(
        GEMINI_API_KEY="clave-sintetica-de-prueba",
        GEMINI_MODEL="modelo-sintetico",
        GEMINI_TIMEOUT_SECONDS=7,
    )
    def test_rechaza_respuestas_sin_candidato_o_sin_texto(self):
        respuestas_invalidas = [
            {"candidates": []},
            {
                "candidates": [
                    {"content": {"parts": []}},
                ],
            },
        ]

        for contenido in respuestas_invalidas:
            with self.subTest(contenido=contenido):
                respuesta = Mock()
                respuesta.raise_for_status.return_value = None
                respuesta.json.return_value = contenido

                with solicitud_http_simulada(respuesta=respuesta):
                    with self.assertRaises(Exception):
                        GeminiService().generate(
                            [{"role": "user", "content": "Consulta sintética"}]
                        )

    @override_settings(
        GEMINI_API_KEY="clave-sintetica-de-prueba",
        GEMINI_MODEL="modelo-sintetico",
        GEMINI_TIMEOUT_SECONDS=7,
    )
    def test_normaliza_timeout_sin_realizar_una_llamada_real(self):
        with solicitud_http_simulada(error=requests.Timeout("timeout sintético")):
            with self.assertRaises(Exception) as error:
                GeminiService().generate(
                    [{"role": "user", "content": "Consulta sintética"}]
                )

        self.assertNotIsInstance(error.exception, requests.Timeout)
