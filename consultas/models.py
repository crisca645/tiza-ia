import uuid

from django.core.validators import MinValueValidator
from django.db import models


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_key = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(session_key=""),
                name="conv_session_key_no_vacia",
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
    content = models.TextField()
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
