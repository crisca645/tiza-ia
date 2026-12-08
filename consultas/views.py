import json
import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.db import transaction
from django.http import Http404, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from consultas.models import (
    Conversation,
    ExternalIdentity,
    Message,
    Subscription,
)
from consultas.services.base import AIServiceError, AIServiceTimeoutError
from consultas.services.encryption import (
    EncryptedValueError,
    EncryptionConfigurationError,
    ensure_encryption_available,
)
from consultas.services.gemini import GeminiService

logger = logging.getLogger(__name__)


def _tiene_suscripcion_vigente(usuario):
    ahora = timezone.now()
    return Subscription.objects.filter(
        user=usuario,
        status=Subscription.Status.ACTIVE,
        starts_at__lte=ahora,
        ends_at__gt=ahora,
    ).exists()


def _error_proteccion_no_disponible():
    logger.warning("consultation_failed code=protection_unavailable")
    return respuesta_error(
        "proteccion_no_disponible",
        "No se puede procesar la información protegida en este momento.",
        503,
    )


def pagina_consulta(request):
    if not request.user.is_authenticated:
        return redirect_to_login(
            request.get_full_path(),
            login_url=reverse("consultas:login"),
        )
    if not request.user.is_active:
        return HttpResponseForbidden("La cuenta no tiene acceso activo.")
    if not request.user.has_perm("consultas.use_consultas"):
        return HttpResponseForbidden("No tienes permiso para usar las consultas.")
    if not _tiene_suscripcion_vigente(request.user):
        return render(
            request,
            "consultas/suscripcion_requerida.html",
            status=403,
        )
    try:
        identidad = _identidad_del_usuario(request.user)
        institucion = identidad.institution if identidad is not None else ""
    except (EncryptionConfigurationError, EncryptedValueError):
        return _error_proteccion_no_disponible()
    if identidad is None:
        return HttpResponseForbidden("No se encontró el perfil de identidad.")
    if not institucion.strip():
        return redirect("consultas:perfil")
    try:
        contexto = _contexto_historial(request)
    except (EncryptionConfigurationError, EncryptedValueError):
        return _error_proteccion_no_disponible()
    return render(request, "consultas/index.html", contexto)


LIMITE_HISTORIAL = 30
LARGO_TITULO = 70


def _titulo_de_consulta(texto):
    titulo = " ".join(texto.split())
    if len(titulo) > LARGO_TITULO:
        titulo = titulo[: LARGO_TITULO - 1].rstrip() + "…"
    return titulo or "Consulta sin título"


def _contexto_historial(request):
    """Conversaciones vigentes de la persona y, si se pidió, una abierta."""
    ahora = timezone.now()
    propias = Conversation.objects.filter(
        owner=request.user,
        expires_at__gt=ahora,
    )
    conversaciones = list(propias.order_by("-updated_at")[:LIMITE_HISTORIAL])

    abierta = None
    solicitada = request.GET.get("c", "")
    if solicitada:
        try:
            identificador = uuid.UUID(solicitada)
        except (ValueError, TypeError):
            identificador = None
        if identificador is not None:
            abierta = propias.filter(pk=identificador).first()

    primeras = {
        mensaje.conversation_id: mensaje
        for mensaje in Message.objects.filter(
            conversation__in=conversaciones,
            sequence=1,
        )
    }
    items = [
        {
            "id": conversacion.id,
            "titulo": _titulo_de_consulta(
                primeras[conversacion.id].content
                if conversacion.id in primeras
                else ""
            ),
            "actualizada": conversacion.updated_at,
            "actual": abierta is not None and conversacion.id == abierta.id,
        }
        for conversacion in conversaciones
    ]

    datos_conversacion = None
    if abierta is not None:
        datos_conversacion = {
            "id": str(abierta.id),
            "mensajes": [
                {
                    "rol": mensaje.role,
                    "contenido": mensaje.content,
                }
                for mensaje in abierta.messages.order_by("sequence")
            ],
        }
    return {
        "conversaciones": items,
        "datos_conversacion": datos_conversacion,
    }


@require_POST
def eliminar_conversacion(request, conversation_id):
    if not request.user.is_authenticated:
        return redirect_to_login(
            reverse("consultas:inicio"),
            login_url=reverse("consultas:login"),
        )
    if not request.user.is_active:
        return HttpResponseForbidden("La cuenta no tiene acceso activo.")
    eliminadas, _ = Conversation.objects.filter(
        pk=conversation_id,
        owner=request.user,
    ).delete()
    if not eliminadas:
        raise Http404("La conversación no existe.")
    return redirect("consultas:inicio")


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


def _identidad_del_usuario(usuario):
    try:
        return usuario.external_identity
    except ExternalIdentity.DoesNotExist:
        return None


def _error_de_acceso_api(request):
    if not request.user.is_authenticated:
        return respuesta_error(
            "autenticacion_requerida",
            "Inicia sesión para usar las consultas.",
            401,
        )
    if not request.user.is_active:
        return respuesta_error(
            "cuenta_inactiva",
            "La cuenta no tiene acceso activo.",
            403,
        )
    if not request.user.has_perm("consultas.use_consultas"):
        return respuesta_error(
            "permiso_denegado",
            "No tienes permiso para usar las consultas.",
            403,
        )
    if not _tiene_suscripcion_vigente(request.user):
        return respuesta_error(
            "suscripcion_requerida",
            "Necesitas una suscripción activa para usar las consultas.",
            403,
        )
    try:
        identidad = _identidad_del_usuario(request.user)
        institucion = identidad.institution if identidad is not None else ""
    except (EncryptionConfigurationError, EncryptedValueError):
        return _error_proteccion_no_disponible()
    if identidad is None:
        return respuesta_error(
            "identidad_no_disponible",
            "No se encontró el perfil de identidad.",
            403,
        )
    if not institucion.strip():
        return respuesta_error(
            "perfil_incompleto",
            "Completa tu institución antes de consultar.",
            403,
        )
    return None


@require_POST
def api_consultas(request):
    error_acceso = _error_de_acceso_api(request)
    if error_acceso is not None:
        return error_acceso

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
            owner=request.user,
            expires_at__gt=timezone.now(),
        ).first()
        if conversacion is None:
            return respuesta_error(
                "conversacion_invalida",
                "La conversación no existe o ya no está disponible.",
                404,
            )

    try:
        ensure_encryption_available()
        if conversacion is not None:
            historial = list(
                conversacion.messages.order_by("sequence").only(
                    "sequence",
                    "role",
                    "content",
                )
            )
    except (EncryptionConfigurationError, EncryptedValueError):
        return _error_proteccion_no_disponible()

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

    try:
        with transaction.atomic():
            if conversacion is None:
                conversacion = Conversation.objects.create(
                    owner=request.user,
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
    except (EncryptionConfigurationError, EncryptedValueError):
        return _error_proteccion_no_disponible()

    return JsonResponse(
        {
            "conversation_id": str(conversacion.id),
            "respuesta": respuesta,
        }
    )
