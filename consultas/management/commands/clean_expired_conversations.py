from django.core.management.base import BaseCommand
from django.utils import timezone

from consultas.models import Conversation


class Command(BaseCommand):
    help = "Elimina las conversaciones cuya fecha de expiración ya venció."

    def handle(self, *args, **options):
        conversaciones_vencidas = Conversation.objects.filter(
            expires_at__lte=timezone.now()
        )
        cantidad = conversaciones_vencidas.count()
        conversaciones_vencidas.delete()
        self.stdout.write(
            self.style.SUCCESS(
                f"Conversaciones vencidas eliminadas: {cantidad}"
            )
        )
