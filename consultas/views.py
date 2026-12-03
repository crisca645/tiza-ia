import json
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from consultas.models import Conversation, Message
from consultas.services.base import AIServiceError, AIServiceTimeoutError
from consultas.services.gemini import GeminiService


def pagina_consulta(request):
    return render(request, "consultas/index.html")


def get_ai_service():
    return GeminiService()


def respuesta_error(codigo, mensaje, estado):
    return JsonResponse(
        {"error": codigo, "mensaje": mensaje},
        status=estado,
    )


def csrf_failure(request, reason=""):
    return respuesta_error(
        "csrf_invalido",
        "No se pudo validar la solicitud. Recarga la página e inténtalo de nuevo.",
        403,
    )


@require_POST
def api_consultas(request):
    try:
        datos = json.loads(request.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return respuesta_error(
            "json_invalido",
            "La solicitud debe contener JSON válido.",
            400,
        )

    if not isinstance(datos, dict) or set(datos) - {"consulta", "conversation_id"}:
        return respuesta_error(
            "solicitud_invalida",
            "La solicitud contiene campos inválidos.",
            400,
        )

    consulta = datos.get("consulta")
    if not isinstance(consulta, str) or not consulta.strip():
        return respuesta_error(
            "consulta_vacia",
            "Escribe una consulta antes de enviarla.",
            400,
        )

    if request.session.session_key is None:
        request.session.create()
    session_key = request.session.session_key

    conversation_id = datos.get("conversation_id")
    conversacion = None
    historial = []

    if conversation_id is not None:
        if not isinstance(conversation_id, str):
            return respuesta_error(
                "conversacion_invalida",
                "La conversación no existe o ya no está disponible.",
                404,
            )
        try:
            conversation_id = uuid.UUID(conversation_id)
        except (ValueError, TypeError, AttributeError):
            return respuesta_error(
                "conversacion_invalida",
                "La conversación no existe o ya no está disponible.",
                404,
            )

        conversacion = Conversation.objects.filter(
            pk=conversation_id,
            session_key=session_key,
            expires_at__gt=timezone.now(),
        ).first()
        if conversacion is None:
            return respuesta_error(
                "conversacion_invalida",
                "La conversación no existe o ya no está disponible.",
                404,
            )

        historial = list(
            conversacion.messages.order_by("sequence").only(
                "sequence",
                "role",
                "content",
            )
        )

    mensajes = [
        {"role": mensaje.role, "content": mensaje.content}
        for mensaje in historial
    ]
    mensajes.append({"role": "user", "content": consulta})

    try:
        respuesta = get_ai_service().generate(mensajes)
    except (AIServiceTimeoutError, TimeoutError):
        return respuesta_error(
            "timeout_proveedor",
            "La consulta tardó demasiado. Inténtalo de nuevo.",
            504,
        )
    except AIServiceError:
        return respuesta_error(
            "error_proveedor",
            "No se pudo obtener una respuesta. Inténtalo de nuevo.",
            502,
        )
    except RuntimeError:
        return respuesta_error(
            "error_proveedor",
            "No se pudo obtener una respuesta. Inténtalo de nuevo.",
            502,
        )

    if not isinstance(respuesta, str) or not respuesta.strip():
        return respuesta_error(
            "respuesta_invalida",
            "No se pudo obtener una respuesta. Inténtalo de nuevo.",
            502,
        )

    respuesta = respuesta.strip()
    ahora = timezone.now()
    expiracion = ahora + timedelta(minutes=settings.CONVERSATION_TTL_MINUTES)

    with transaction.atomic():
        if conversacion is None:
            conversacion = Conversation.objects.create(
                session_key=session_key,
                expires_at=expiracion,
            )
            secuencia_inicial = 1
        else:
            secuencia_inicial = max(
                (mensaje.sequence for mensaje in historial),
                default=0,
            ) + 1
            conversacion.expires_at = expiracion
            conversacion.save(update_fields=["expires_at", "updated_at"])

        Message.objects.create(
            conversation=conversacion,
            sequence=secuencia_inicial,
            role=Message.Role.USER,
            content=consulta,
        )
        Message.objects.create(
            conversation=conversacion,
            sequence=secuencia_inicial + 1,
            role=Message.Role.ASSISTANT,
            content=respuesta,
        )

    return JsonResponse(
        {
            "conversation_id": str(conversacion.id),
            "respuesta": respuesta,
        }
    )
