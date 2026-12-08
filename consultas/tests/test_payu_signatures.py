import hashlib
import hmac
from decimal import Decimal
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from consultas.services.payu import (
    normalizar_valor_confirmacion,
    verificar_firma_confirmacion,
)
from consultas.services.payu_config import ConfiguracionPayU


@override_settings(
    PAYU_ENV="sandbox",
    PAYU_MERCHANT_ID="443322",
    PAYU_ACCOUNT_ID="332244",
    PAYU_API_KEY="api-key-firma-sintetica",
    PAYU_CONFIRMATION_SECRET="secreto-firma-sintetico",
    PAYU_RESPONSE_URL="https://tiza-firma.synthetic.test/retorno",
    PAYU_CONFIRMATION_URL="https://tiza-firma.synthetic.test/confirmacion",
    PAYU_PRODUCTION_URL="",
)
class PruebasFirmasPayU(SimpleTestCase):
    def setUp(self):
        self.configuracion = ConfiguracionPayU(
            environment="sandbox",
            merchant_id="443322",
            account_id="332244",
            api_key="api-key-firma-sintetica",
            confirmation_secret="secreto-firma-sintetico",
            response_url="https://tiza-firma.synthetic.test/retorno",
            confirmation_url="https://tiza-firma.synthetic.test/confirmacion",
            production_url="",
        )

    def test_normaliza_decimales_segun_la_regla_de_payu(self):
        casos = (
            ("20000.00", Decimal("20000.00"), "20000.0"),
            ("20000.01", Decimal("20000.01"), "20000.01"),
            ("20000.10", Decimal("20000.10"), "20000.1"),
            ("100", Decimal("100.00"), "100.0"),
        )
        for recibido, esperado, texto_esperado in casos:
            with self.subTest(recibido=recibido):
                importe, texto = normalizar_valor_confirmacion(recibido)
                self.assertEqual(importe, esperado)
                self.assertEqual(texto, texto_esperado)

    def test_rechaza_importes_no_decimales_inseguros_o_fuera_de_rango(self):
        for recibido in (
            "",
            "NaN",
            "Infinity",
            "20,000.00",
            "0",
            "-1",
            "1.001",
            "1e3",
            " 100.00",
        ):
            with self.subTest(recibido=recibido):
                with self.assertRaises(ValueError):
                    normalizar_valor_confirmacion(recibido)

    def test_reconstruye_hmac_con_la_cadena_payu_y_secreto_configurado(self):
        datos = {
            "merchant_id": "443322",
            "reference_sale": "referencia-firma-sintetica",
            "value": "20000.00",
            "currency": "COP",
            "state_pol": "4",
        }
        cadena = (
            "api-key-firma-sintetica~443322~referencia-firma-sintetica~"
            "20000.0~COP~4"
        )
        datos["sign"] = hmac.new(
            b"secreto-firma-sintetico",
            cadena.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        self.assertTrue(
            verificar_firma_confirmacion(datos, self.configuracion)
        )

    def test_ejemplo_oficial_payu_checkout_sha256_y_md5(self):
        # Ejemplo público de la documentación de PayU (credenciales públicas).
        cadena = "4Vj8eK4rloUd272L48hsrarnUA~508029~TestPayU~20000~COP"
        self.assertEqual(
            hashlib.md5(cadena.encode()).hexdigest(),
            "7ee7cf808ce6a39b17481c54f2c57acc",
        )
        self.assertEqual(
            hashlib.sha256(cadena.encode()).hexdigest(),
            "af3899a22336b79db46006491d15813158826f944599bf3bf601e2327f898022",
        )

    def _datos_firma(self):
        return {
            "merchant_id": "443322",
            "reference_sale": "referencia-firma-sintetica",
            "value": "20000.00",
            "currency": "COP",
            "state_pol": "4",
        }

    def test_acepta_firma_md5_simple_de_payu(self):
        datos = self._datos_firma()
        cadena = "api-key-firma-sintetica~443322~referencia-firma-sintetica~20000.0~COP~4"
        datos["sign"] = hashlib.md5(cadena.encode()).hexdigest()
        self.assertTrue(verificar_firma_confirmacion(datos, self.configuracion))
        datos["sign"] = "0" * 32
        self.assertFalse(verificar_firma_confirmacion(datos, self.configuracion))

    def test_acepta_firma_sha256_simple_de_payu(self):
        datos = self._datos_firma()
        cadena = "api-key-firma-sintetica~443322~referencia-firma-sintetica~20000.0~COP~4"
        datos["sign"] = hashlib.sha256(cadena.encode()).hexdigest()
        self.assertTrue(verificar_firma_confirmacion(datos, self.configuracion))

    def test_compara_la_firma_con_hmac_compare_digest(self):
        datos = {
            "merchant_id": "443322",
            "reference_sale": "referencia-firma-sintetica",
            "value": "20000.00",
            "currency": "COP",
            "state_pol": "4",
            "sign": "a" * 64,
        }
        with patch(
            "consultas.services.payu.hmac.compare_digest",
            return_value=True,
        ) as comparar:
            self.assertTrue(
                verificar_firma_confirmacion(datos, self.configuracion)
            )

        comparar.assert_called_once()

    def test_firma_invalida_se_rechaza(self):
        datos = {
            "merchant_id": "443322",
            "reference_sale": "referencia-firma-sintetica",
            "value": "20000.00",
            "currency": "COP",
            "state_pol": "4",
            "sign": "0" * 64,
        }

        self.assertFalse(
            verificar_firma_confirmacion(datos, self.configuracion)
        )
