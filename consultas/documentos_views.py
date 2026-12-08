import json
import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.db import transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from consultas import views as vistas
from consultas.models import Conversation, Message, Subscription
from consultas.services.base import AIServiceError, AIServiceTimeoutError
from consultas.services.encryption import (
    EncryptedValueError,
    EncryptionConfigurationError,
    ensure_encryption_available,
)

logger = logging.getLogger(__name__)

PLAN_AVANZADO = "avanzado"
LARGO_MAXIMO_CASO = 4000

TIPOS_DOCUMENTO = {
    "resolucion_rectoral": "resolución rectoral",
    "acta_consejo_directivo": "acta de consejo directivo",
    "circular": "circular a la comunidad educativa",
    "respuesta_derecho_peticion": "respuesta a un derecho de petición",
}

AVISO_REVISION = (
    "---\n\n"
    "*Borrador generado con inteligencia artificial. Debe ser revisado por "
    "una persona con criterio jurídico antes de firmarse o usarse.*"
)


def construir_instruccion(tipo_texto, caso):
    return (
        "Eres un asistente que redacta borradores de documentos para "
        "instituciones educativas de Colombia. Redacta un borrador de "
        f"{tipo_texto} con estructura formal y clara: encabezado, "
        "consideraciones con su fundamento normativo cuando aplique, "
        "cuerpo o parte resolutiva y espacio para firmas.\n\n"
        "Reglas:\n"
        "- Usa marcadores entre corchetes, como [NOMBRE DE LA INSTITUCIÓN], "
        "[FECHA] o [NÚMERO], para todo dato que no esté en el caso. No "
        "inventes nombres, fechas, números ni datos personales.\n"
        "- No inventes normas ni números de artículos. Cita solo normas que "
        "conozcas con certeza y recuerda que deben verificarse.\n"
        "- Escribe en español formal y usa títulos con # para las "
        "secciones.\n\n"
        f"Caso descrito por la persona usuaria:\n{caso}"
    )


def _tiene_plan_avanzado(usuario):
    ahora = timezone.now()
    return Subscription.objects.filter(
        user=usuario,
        plan__slug=PLAN_AVANZADO,
        status=Subscription.Status.ACTIVE,
        starts_at__lte=ahora,
        ends_at__gt=ahora,
    ).exists()


def _error_de_acceso_pagina(request):
    if not request.user.is_authenticated:
        return redirect_to_login(
            request.get_full_path(),
            login_url=reverse("consultas:login"),
        )
    if not request.user.is_active:
        return HttpResponseForbidden("La cuenta no tiene acceso activo.")
    if not request.user.has_perm("consultas.use_consultas"):
        return HttpResponseForbidden("No tienes permiso para usar las consultas.")
    if not vistas._tiene_suscripcion_vigente(request.user):
        return render(
            request,
            "consultas/suscripcion_requerida.html",
            status=403,
        )
    try:
        identidad = vistas._identidad_del_usuario(request.user)
        institucion = identidad.institution if identidad is not None else ""
    except (EncryptionConfigurationError, EncryptedValueError):
        return vistas._error_proteccion_no_disponible()
    if identidad is None:
        return HttpResponseForbidden("No se encontró el perfil de identidad.")
    if not institucion.strip():
        return redirect("consultas:perfil")
    return None


@require_GET
def pagina_documentos(request):
    error = _error_de_acceso_pagina(request)
    if error is not None:
        return error
    if not _tiene_plan_avanzado(request.user):
        return render(request, "consultas/plan_avanzado_requerido.html", status=403)
    return render(
        request,
        "consultas/documentos.html",
        {
            "tipos": list(TIPOS_DOCUMENTO.items()),
            "largo_maximo": LARGO_MAXIMO_CASO,
        },
    )


@require_POST
def api_documentos(request):
    error_acceso = vistas._error_de_acceso_api(request)
    if error_acceso is not None:
        return error_acceso
    if not _tiene_plan_avanzado(request.user):
        return vistas.respuesta_error(
            "plan_avanzado_requerido",
            "La generación de documentos es una función del Plan Avanzado.",
            403,
        )

    try:
        datos = json.loads(request.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return vistas.respuesta_error(
            "json_invalido", "La solicitud debe contener JSON válido.", 400
        )
    if not isinstance(datos, dict) or set(datos) != {"tipo", "caso"}:
        return vistas.respuesta_error(
            "solicitud_invalida", "La solicitud contiene campos inválidos.", 400
        )

    tipo, caso = datos["tipo"], datos["caso"]
    if not isinstance(tipo, str) or tipo not in TIPOS_DOCUMENTO:
        return vistas.respuesta_error(
            "tipo_invalido", "Elige un tipo de documento de la lista.", 400
        )
    if not isinstance(caso, str) or not caso.strip():
        return vistas.respuesta_error(
            "caso_vacio", "Describe el caso antes de generar el documento.", 400
        )
    caso = caso.strip()
    if len(caso) > LARGO_MAXIMO_CASO:
        return vistas.respuesta_error(
            "caso_demasiado_largo",
            f"Describe el caso en máximo {LARGO_MAXIMO_CASO} caracteres.",
            400,
        )

    try:
        ensure_encryption_available()
    except (EncryptionConfigurationError, EncryptedValueError):
        return vistas._error_proteccion_no_disponible()

    tipo_texto = TIPOS_DOCUMENTO[tipo]
    try:
        borrador = vistas.get_ai_service().generate(
            [{"role": "user", "content": construir_instruccion(tipo_texto, caso)}]
        )
    except (AIServiceTimeoutError, TimeoutError):
        return vistas.respuesta_error(
            "timeout_proveedor",
            "La generación tardó demasiado. Inténtalo de nuevo.",
            504,
        )
    except (AIServiceError, RuntimeError):
        return vistas.respuesta_error(
            "error_proveedor",
            "No se pudo generar el documento. Inténtalo de nuevo.",
            502,
        )
    if not isinstance(borrador, str) or not borrador.strip():
        return vistas.respuesta_error(
            "respuesta_invalida",
            "No se pudo generar el documento. Inténtalo de nuevo.",
            502,
        )

    pregunta = f"Redactar {tipo_texto}: {caso}"
    respuesta = f"{borrador.strip()}\n\n{AVISO_REVISION}"
    expiracion = timezone.now() + timedelta(
        minutes=settings.CONVERSATION_TTL_MINUTES
    )
    try:
        with transaction.atomic():
            conversacion = Conversation.objects.create(
                owner=request.user, expires_at=expiracion
            )
            Message.objects.create(
                conversation=conversacion,
                sequence=1,
                role=Message.Role.USER,
                content=pregunta,
            )
            Message.objects.create(
                conversation=conversacion,
                sequence=2,
                role=Message.Role.ASSISTANT,
                content=respuesta,
            )
    except (EncryptionConfigurationError, EncryptedValueError):
        return vistas._error_proteccion_no_disponible()

    return JsonResponse({"conversation_id": str(conversacion.id)})
