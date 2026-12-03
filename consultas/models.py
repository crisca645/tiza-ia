import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from consultas.fields import EncryptedCharField, EncryptedTextField


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="conversations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()

    class Meta:
        permissions = [
            ("use_consultas", "Puede usar las consultas jurídicas"),
            ("manage_accounts", "Puede gestionar las cuentas de usuario"),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding and self.owner_id is None:
            raise ValidationError(
                {"owner": "Toda conversación nueva debe tener una persona propietaria."}
            )
        return super().save(*args, **kwargs)


class ExternalIdentity(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="external_identity",
    )
    issuer = models.URLField(max_length=255)
    subject = models.CharField(max_length=255)
    name = EncryptedCharField(
        max_length=1200,
        clear_max_length=200,
        blank=True,
    )
    email = EncryptedCharField(
        max_length=1920,
        clear_max_length=320,
        blank=True,
    )
    institution = EncryptedCharField(
        max_length=1200,
        clear_max_length=200,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["issuer", "subject"],
                name="uniq_external_issuer_subject",
            ),
        ]


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user", "Usuario"
        ASSISTANT = "assistant", "Asistente"

    id = models.BigAutoField(primary_key=True)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sequence = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    role = models.CharField(max_length=9, choices=Role.choices)
    content = EncryptedTextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "sequence"],
                name="uniq_msg_conv_seq",
            ),
            models.CheckConstraint(
                condition=models.Q(sequence__gte=1),
                name="msg_sequence_positiva",
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=["user", "assistant"]),
                name="msg_role_valido",
            ),
            models.CheckConstraint(
                condition=~models.Q(content=""),
                name="msg_content_no_vacio",
            ),
        ]


class Plan(models.Model):
    slug = models.SlugField(max_length=32, unique=True)
    name = models.CharField(max_length=100)
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    currency = models.CharField(max_length=3, default="COP")
    period_months = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["price"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gt=0),
                name="plan_price_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(period_months__gt=0),
                name="plan_period_month_positive",
            ),
        ]

    def __str__(self):
        return self.name


class PaymentAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        APPROVED = "approved", "Aprobado"
        REJECTED = "rejected", "Rechazado"
        CANCELLED = "cancelled", "Cancelado"
        EXPIRED = "expired", "Expirado"

    class Environment(models.TextChoices):
        SANDBOX = "sandbox", "Sandbox"
        PRODUCTION = "production", "Producción"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payment_attempts",
    )
    plan = models.ForeignKey(
        Plan,
        on_delete=models.PROTECT,
        related_name="payment_attempts",
    )
    reference_sale = models.CharField(max_length=255, unique=True)
    expected_amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="COP")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    environment = models.CharField(
        max_length=10,
        choices=Environment.choices,
        default=Environment.SANDBOX,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "pending",
                        "approved",
                        "rejected",
                        "cancelled",
                        "expired",
                    ]
                ),
                name="payment_attempt_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    environment__in=[
                        "sandbox",
                        "production",
                    ]
                ),
                name="payment_attempt_environment_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(expected_amount__gt=0),
                name="payment_attempt_amount_positive",
            ),
        ]


class PayUTransaction(models.Model):
    payment_attempt = models.ForeignKey(
        PaymentAttempt,
        on_delete=models.CASCADE,
        related_name="payu_transactions",
    )
    transaction_id = models.CharField(max_length=36, unique=True)
    reference_pol = models.CharField(max_length=255, blank=True, null=True)
    provider_state = models.CharField(max_length=32)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    signature_verified = models.BooleanField()
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["received_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="payu_transaction_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(signature_verified=True),
                name="payu_transaction_signature_verified",
            ),
        ]


class Subscription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Activa"
        SCHEDULED = "scheduled", "Programada"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscriptions",
    )
    plan = models.ForeignKey(
        Plan,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    payment_attempt = models.OneToOneField(
        PaymentAttempt,
        on_delete=models.PROTECT,
        related_name="subscription",
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")),
                name="subscription_period_ordered",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "scheduled"]),
                name="subscription_status_valid",
            ),
        ]
