from pathlib import Path

from django.test import TestCase


class PruebasPaginaConsulta(TestCase):
    def test_inicio_muestra_formulario_accesible_aviso_y_javascript(self):
        respuesta = self.client.get("/")

        self.assertEqual(respuesta.status_code, 200)
        contenido = respuesta.content.decode("utf-8")
        self.assertIn('<label for="consulta">', contenido)
        self.assertIn('name="consulta"', contenido)
        self.assertContains(respuesta, "No ingreses datos personales")
        self.assertContains(respuesta, "app.js")

        ruta_javascript = (
            Path(__file__).resolve().parents[1]
            / "static"
            / "consultas"
            / "app.js"
        )
        codigo_javascript = ruta_javascript.read_text(encoding="utf-8")
        self.assertIn("fetch(", codigo_javascript)
        self.assertIn("/api/consultas/", codigo_javascript)
