import uuid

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
