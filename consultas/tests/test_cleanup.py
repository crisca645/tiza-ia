from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from consultas.models import Conversation, Message


class PruebasLimpiezaDeConversaciones(TestCase):
    def crear_conversacion(self, session_key, expires_at):
        conversacion = Conversation.objects.create(
            session_key=session_key,
            expires_at=expires_at,
        )
        mensaje = Message.objects.create(
            conversation=conversacion,
            sequence=1,
            role="user",
            content="Consulta sintética",
        )
        return conversacion, mensaje

    def test_elimina_conversaciones_vencidas_y_sus_mensajes(self):
        ahora = timezone.now()
        vencida, mensaje_vencido = self.crear_conversacion(
            "sesion-vencida",
            ahora - timedelta(seconds=1),
        )
        vigente, mensaje_vigente = self.crear_conversacion(
            "sesion-vigente",
            ahora + timedelta(hours=1),
        )

        call_command("clean_expired_conversations")

        self.assertFalse(Conversation.objects.filter(pk=vencida.pk).exists())
        self.assertFalse(Message.objects.filter(pk=mensaje_vencido.pk).exists())
        self.assertTrue(Conversation.objects.filter(pk=vigente.pk).exists())
        self.assertTrue(Message.objects.filter(pk=mensaje_vigente.pk).exists())
