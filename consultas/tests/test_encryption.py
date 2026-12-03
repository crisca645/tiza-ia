from cryptography.fernet import Fernet, InvalidToken
from django.test import SimpleTestCase, override_settings

from consultas.services.encryption import (
    EncryptionConfigurationError,
    EncryptedValueError,
    decrypt_value,
    encrypt_value,
    rotate_value,
)
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


def clave_sintetica():
    return Fernet.generate_key().decode("ascii")


class PruebasServicioCifrado(CryptoTestSettingsMixin, SimpleTestCase):
    def test_cifra_y_descifra_con_token_versionado(self):
        clave = clave_sintetica()

        with override_settings(ENCRYPTION_KEY=clave, ENCRYPTION_OLD_KEYS=()):
            token = encrypt_value("contenido sensible sintético")

            self.assertTrue(token.startswith("enc:v1:"))
            self.assertNotIn("contenido sensible sintético", token)
            self.assertEqual(
                decrypt_value(token),
                "contenido sensible sintético",
            )

    def test_rechaza_token_alterado_sin_revelar_su_contenido(self):
        clave = clave_sintetica()

        with override_settings(ENCRYPTION_KEY=clave, ENCRYPTION_OLD_KEYS=()):
            token = encrypt_value("centinela confidencial sintético")
            token_alterado = token[:-1] + ("A" if token[-1] != "A" else "B")

            with self.assertRaises(EncryptedValueError) as error:
                decrypt_value(token_alterado)

        self.assertNotIn("centinela confidencial sintético", str(error.exception))
        self.assertNotIn(token_alterado, str(error.exception))

    def test_falla_cerrado_si_falta_la_clave_o_es_invalida(self):
        for clave in ("", "clave-invalida-sintetica"):
            with self.subTest(clave_configurada=bool(clave)):
                with override_settings(
                    ENCRYPTION_KEY=clave,
                    ENCRYPTION_OLD_KEYS=(),
                ):
                    with self.assertRaises(EncryptionConfigurationError):
                        encrypt_value("no persistir en claro")

    def test_descifra_con_clave_anterior_y_cifra_solo_con_la_activa(self):
        clave_anterior = clave_sintetica()
        clave_activa = clave_sintetica()
        token_anterior = Fernet(clave_anterior.encode("ascii")).encrypt(
            b"mensaje anterior sintetico"
        )
        token_versionado = "enc:v1:" + token_anterior.decode("ascii")

        with override_settings(
            ENCRYPTION_KEY=clave_activa,
            ENCRYPTION_OLD_KEYS=(clave_anterior,),
        ):
            self.assertEqual(
                decrypt_value(token_versionado),
                "mensaje anterior sintetico",
            )
            token_nuevo = encrypt_value("mensaje nuevo sintetico")

        self.assertEqual(
            Fernet(clave_activa.encode("ascii")).decrypt(
                token_nuevo.removeprefix("enc:v1:").encode("ascii")
            ),
            b"mensaje nuevo sintetico",
        )
        with self.assertRaises(InvalidToken):
            Fernet(clave_anterior.encode("ascii")).decrypt(
                token_nuevo.removeprefix("enc:v1:").encode("ascii")
            )

    def test_rotacion_reescribe_con_la_clave_activa(self):
        clave_anterior = clave_sintetica()
        clave_activa = clave_sintetica()
        token_anterior = "enc:v1:" + Fernet(
            clave_anterior.encode("ascii")
        ).encrypt(b"contenido para rotar").decode("ascii")

        with override_settings(
            ENCRYPTION_KEY=clave_activa,
            ENCRYPTION_OLD_KEYS=(clave_anterior,),
        ):
            token_rotado = rotate_value(token_anterior)
            self.assertEqual(
                decrypt_value(token_rotado),
                "contenido para rotar",
            )

        self.assertEqual(
            Fernet(clave_activa.encode("ascii")).decrypt(
                token_rotado.removeprefix("enc:v1:").encode("ascii")
            ),
            b"contenido para rotar",
        )

    def test_no_interpreta_texto_claro_como_valor_cifrado(self):
        with self.assertRaises(EncryptedValueError):
            decrypt_value("texto legado que no debe revelarse")
