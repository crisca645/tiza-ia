from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from consultas.models import ExternalIdentity


class Command(BaseCommand):
    help = "Habilita como administrador una identidad Auth0 ya vinculada."

    def add_arguments(self, parser):
        parser.add_argument(
            "--subject",
            required=True,
            help="Subject OIDC de la identidad externa ya vinculada.",
        )

    def handle(self, *args, subject, **options):
        identidades = ExternalIdentity.objects.select_related("user").filter(
            subject=subject
        )
        if identidades.count() != 1:
            raise CommandError(
                "No se encontró una identidad externa única para la operación."
            )

        identidad = identidades.get()
        usuario = identidad.user
        if usuario.is_superuser:
            raise CommandError(
                "La operación no crea ni modifica cuentas superusuario."
            )

        try:
            grupo_admin = Group.objects.get(name="administrador")
        except Group.DoesNotExist as error:
            raise CommandError(
                "No está configurado el grupo administrador."
            ) from error

        with transaction.atomic():
            usuario.groups.set([grupo_admin])
            usuario.is_active = True
            usuario.is_staff = True
            usuario.set_unusable_password()
            usuario.save(
                update_fields=["is_active", "is_staff", "password"]
            )

        self.stdout.write("La cuenta fue habilitada como administradora.")
