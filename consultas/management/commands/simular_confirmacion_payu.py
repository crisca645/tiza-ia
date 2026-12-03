import hashlib
import hmac
import os
import uuid
from urllib.parse import urlencode

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.test import Client, override_settings

from consultas.models import PaymentAttempt
from consultas.services.payu import (
    formato_importe_payu,
    normalizar_valor_confirmacion,
)


class Command(BaseCommand):
    help = "Envía una confirmación PayU sintética al endpoint local de Django."

    def add_arguments(self, parser):
        parser.add_argument("--reference-sale")
        parser.add_argument(
            "--state-pol",
            choices=("4", "5", "6"),
            default="4",
        )

    def handle(self, *args, **options):
        if settings.PAYU_ENV != "sandbox":
            raise CommandError("El simulador solo funciona con PAYU_ENV=sandbox.")
        if not options["reference_sale"]:
            raise CommandError("Indica la referencia con --reference-sale.")

        merchant_id = os.environ.get("PAYU_TEST_MERCHANT_ID", "").strip()
        api_key = os.environ.get("PAYU_TEST_API_KEY", "").strip()
        confirmation_secret = (
            os.environ.get("PAYU_TEST_CONFIRMATION_SECRET", "").strip()
            or api_key
        )
        if not merchant_id or not api_key or not confirmation_secret:
            raise CommandError(
                "Define PAYU_TEST_MERCHANT_ID, PAYU_TEST_API_KEY y, "
                "opcionalmente, PAYU_TEST_CONFIRMATION_SECRET."
            )

        intento = (
            PaymentAttempt.objects.select_related("plan")
            .filter(
                reference_sale=options["reference_sale"],
                environment=PaymentAttempt.Environment.SANDBOX,
                status=PaymentAttempt.Status.PENDING,
            )
            .first()
        )
        if intento is None:
            raise CommandError(
                "No existe un intento sandbox pendiente para esa referencia."
            )

        valor = formato_importe_payu(intento.expected_amount)
        _, valor_firmado = normalizar_valor_confirmacion(valor)
        estado = options["state_pol"]
        datos = {
            "merchant_id": merchant_id,
            "reference_sale": intento.reference_sale,
            "value": valor,
            "currency": intento.currency,
            "state_pol": estado,
            "transaction_id": f"local-{uuid.uuid4().hex[:24]}",
        }
        cadena = "~".join(
            (
                api_key,
                merchant_id,
                intento.reference_sale,
                valor_firmado,
                intento.currency,
                estado,
            )
        )
        datos["sign"] = hmac.new(
            confirmation_secret.encode("utf-8"),
            cadena.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        with override_settings(
            PAYU_ENV="sandbox",
            PAYU_MERCHANT_ID=merchant_id,
            PAYU_API_KEY=api_key,
            PAYU_CONFIRMATION_SECRET=confirmation_secret,
            PAYU_PRODUCTION_URL="",
        ):
            respuesta = Client().post(
                "/suscripciones/pagos/confirmacion/",
                data=urlencode(datos),
                content_type="application/x-www-form-urlencoded",
            )

        if respuesta.status_code != 200:
            raise CommandError(
                "La confirmación sintética fue rechazada por la aplicación."
            )

        resultado = {
            "4": "approved",
            "5": "expired",
            "6": "rejected",
        }[estado]
        self.stdout.write(f"Confirmación local procesada: {resultado}")
