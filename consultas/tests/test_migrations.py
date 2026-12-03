from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from consultas.models import Conversation
from consultas.tests.crypto_test_settings import CryptoTestSettingsMixin


@override_settings(
    SECRET_KEY="django-migraciones-sintetico",
    DEBUG=True,
    ALLOWED_HOSTS=["testserver"],
    SESSION_COOKIE_SECURE=False,
    CSRF_COOKIE_SECURE=False,
    AUTH0_DOMAIN="auth0-migraciones.test",
    AUTH0_CLIENT_ID="cliente-migraciones-sintetico",
    AUTH0_CLIENT_SECRET="secreto-migraciones-sintetico",
    GEMINI_API_KEY="gemini-migraciones-sintetico",
    GEMINI_MODEL="gemini-migraciones-prueba",
    GEMINI_TIMEOUT_SECONDS=5,
    CONVERSATION_TTL_MINUTES=60,
)
class PruebasMigracionPropiedadUsuario(
    CryptoTestSettingsMixin,
    TransactionTestCase,
):
    migrate_from = ("consultas", "0002_user_ownership")
    migrate_to = ("consultas", "0003_finalize_user_ownership")

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_migracion_conserva_filas_anonimas_y_duenos_sin_session_key(self):
        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_from])
        aplicaciones_anteriores = executor.loader.project_state(
            [self.migrate_from]
        ).apps
        UsuarioAnterior = aplicaciones_anteriores.get_model("auth", "User")
        ConversacionAnterior = aplicaciones_anteriores.get_model(
            "consultas",
            "Conversation",
        )
        MensajeAnterior = aplicaciones_anteriores.get_model("consultas", "Message")
        usuario = UsuarioAnterior.objects.create(
            username="usuario-migracion-sintetico",
            password="!",
        )
        anonima = ConversacionAnterior.objects.create(
            session_key="sesion-anonima-sintetica",
            owner_id=None,
            expires_at=timezone.now(),
        )
        propia = ConversacionAnterior.objects.create(
            session_key="sesion-propietaria-sintetica",
            owner_id=usuario.pk,
            expires_at=timezone.now(),
        )
        MensajeAnterior.objects.create(
            conversation_id=anonima.pk,
            sequence=1,
            role="user",
            content="Mensaje anónimo sintético",
        )
        MensajeAnterior.objects.create(
            conversation_id=propia.pk,
            sequence=1,
            role="user",
            content="Mensaje propio sintético",
        )

        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_to])
        aplicaciones_nuevas = executor.loader.project_state([self.migrate_to]).apps
        ConversacionNueva = aplicaciones_nuevas.get_model(
            "consultas",
            "Conversation",
        )
        MensajeNuevo = aplicaciones_nuevas.get_model("consultas", "Message")
        anonima_nueva = ConversacionNueva.objects.get(pk=anonima.pk)
        propia_nueva = ConversacionNueva.objects.get(pk=propia.pk)

        self.assertNotIn(
            "session_key",
            [campo.name for campo in ConversacionNueva._meta.fields],
        )
        self.assertIsNone(anonima_nueva.owner_id)
        self.assertEqual(propia_nueva.owner_id, usuario.pk)
        self.assertEqual(
            MensajeNuevo.objects.filter(conversation_id=anonima.pk).count(),
            1,
        )
        self.assertEqual(
            MensajeNuevo.objects.filter(conversation_id=propia.pk).count(),
            1,
        )

    def test_conversacion_nueva_exige_propietario(self):
        with self.assertRaises(ValidationError):
            Conversation.objects.create(expires_at=timezone.now())
