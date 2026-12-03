from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from consultas.services.encryption import EncryptionConfigurationError
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


class PruebasMigracionCifrado(CryptoTestSettingsMixin, TransactionTestCase):
    migrate_from = ("consultas", "0003_finalize_user_ownership")
    migrate_to = ("consultas", "0004_encrypt_sensitive_data")

    def tearDown(self):
        MigrationExecutor(connection).migrate(
            MigrationExecutor(connection).loader.graph.leaf_nodes()
        )
        super().tearDown()

    def preparar_datos_heredados(self):
        MigrationExecutor(connection).migrate([self.migrate_from])
        aplicaciones = MigrationExecutor(connection).loader.project_state(
            [self.migrate_from]
        ).apps
        Usuario = aplicaciones.get_model("auth", "User")
        Identidad = aplicaciones.get_model("consultas", "ExternalIdentity")
        Conversacion = aplicaciones.get_model("consultas", "Conversation")
        Mensaje = aplicaciones.get_model("consultas", "Message")

        usuario = Usuario.objects.create(
            username="usuario-migracion-cifrado",
            password="!",
        )
        identidad = Identidad.objects.create(
            user_id=usuario.pk,
            issuer="https://auth0.test.local/",
            subject="auth0|migracion-cifrado",
            name="Nombre heredado centinela",
            institution="Institución heredada centinela",
        )
        conversacion = Conversacion.objects.create(
            owner_id=usuario.pk,
            expires_at=timezone.now(),
        )
        mensaje = Mensaje.objects.create(
            conversation_id=conversacion.pk,
            sequence=1,
            role="user",
            content="Consulta heredada centinela",
        )
        return identidad.pk, mensaje.pk

    def valores_almacenados(self, identidad_id, mensaje_id):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT name, institution FROM consultas_externalidentity "
                "WHERE id = %s",
                [identidad_id],
            )
            identidad = cursor.fetchone()
            cursor.execute(
                "SELECT content FROM consultas_message WHERE id = %s",
                [mensaje_id],
            )
            mensaje = cursor.fetchone()[0]
        return (*identidad, mensaje)

    def test_migra_y_revierte_con_claves_validas(self):
        identidad_id, mensaje_id = self.preparar_datos_heredados()
        MigrationExecutor(connection).migrate([self.migrate_to])

        valores = self.valores_almacenados(identidad_id, mensaje_id)
        self.assertTrue(all(valor.startswith("enc:v1:") for valor in valores))
        self.assertNotIn("Nombre heredado centinela", valores[0])
        self.assertNotIn("Consulta heredada centinela", valores[2])

        aplicaciones_cifradas = MigrationExecutor(connection).loader.project_state(
            [self.migrate_to]
        ).apps
        IdentidadCifrada = aplicaciones_cifradas.get_model(
            "consultas",
            "ExternalIdentity",
        )
        MensajeCifrado = aplicaciones_cifradas.get_model("consultas", "Message")

        self.assertEqual(
            IdentidadCifrada.objects.get(pk=identidad_id).institution,
            "Institución heredada centinela",
        )
        self.assertEqual(
            MensajeCifrado.objects.get(pk=mensaje_id).content,
            "Consulta heredada centinela",
        )

        MigrationExecutor(connection).migrate([self.migrate_from])
        self.assertEqual(
            self.valores_almacenados(identidad_id, mensaje_id),
            (
                "Nombre heredado centinela",
                "Institución heredada centinela",
                "Consulta heredada centinela",
            ),
        )

    def test_migracion_adelante_sin_clave_no_modifica_datos_heredados(self):
        identidad_id, mensaje_id = self.preparar_datos_heredados()
        valores_antes = self.valores_almacenados(identidad_id, mensaje_id)

        with override_settings(ENCRYPTION_KEY="", ENCRYPTION_OLD_KEYS=()):
            with self.assertRaises(EncryptionConfigurationError):
                MigrationExecutor(connection).migrate([self.migrate_to])

        self.assertEqual(
            self.valores_almacenados(identidad_id, mensaje_id),
            valores_antes,
        )

    def test_reversion_sin_clave_conserva_tokens_cifrados(self):
        identidad_id, mensaje_id = self.preparar_datos_heredados()
        MigrationExecutor(connection).migrate([self.migrate_to])
        valores_cifrados = self.valores_almacenados(identidad_id, mensaje_id)

        with override_settings(ENCRYPTION_KEY="", ENCRYPTION_OLD_KEYS=()):
            with self.assertRaises(EncryptionConfigurationError):
                MigrationExecutor(connection).migrate([self.migrate_from])

        self.assertEqual(
            self.valores_almacenados(identidad_id, mensaje_id),
            valores_cifrados,
        )
