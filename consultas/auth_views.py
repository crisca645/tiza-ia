import hashlib
import json
import logging
from collections.abc import Mapping
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model, login as auth_login, logout as auth_logout
from django.contrib.auth.models import Group
from django.conf import settings
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from consultas.models import ExternalIdentity
from consultas.services.auth0 import Auth0OIDCService
from consultas.services.base import (
    Auth0AuthenticationError,
    Auth0CancelledError,
    Auth0ConfigurationError,
    Auth0ProviderError,
    Auth0StateError,
)
from consultas.services.encryption import (
    EncryptedValueError,
    EncryptionConfigurationError,
    ensure_encryption_available,
)

logger = logging.getLogger(__name__)


def get_auth0_service():
    return Auth0OIDCService()


def _issuer_configurado():
    dominio = settings.AUTH0_DOMAIN.removeprefix("https://").rstrip("/")
    return f"https://{dominio}/"


def _destino_interno(request, destino):
    if not isinstance(destino, str) or not destino.startswith("/"):
        return None

    try:
        partes = urlsplit(destino)
    except ValueError:
        return None
    if partes.scheme or partes.netloc:
        return None
    if not url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return None
    return destino


def _respuesta_error(codigo, mensaje, estado):
    return JsonResponse({"error": codigo, "mensaje": mensaje}, status=estado)


def _error_proteccion_no_disponible():
    logger.warning("profile_failed code=protection_unavailable")
    return _respuesta_error(
        "proteccion_no_disponible",
        "No se puede procesar la información protegida en este momento.",
        503,
    )


def _identidad_verificada(token):
    informacion = token.get("userinfo")
    if not isinstance(informacion, Mapping):
        raise Auth0AuthenticationError("La identidad recibida no es válida.")

    issuer = informacion.get("iss")
    subject = informacion.get("sub")
    if (
        not isinstance(issuer, str)
        or issuer != _issuer_configurado()
        or not isinstance(subject, str)
        or not subject.strip()
    ):
        raise Auth0AuthenticationError("La identidad recibida no es válida.")

    name = informacion.get("name")
    email = informacion.get("email")
    return {
        "issuer": issuer,
        "subject": subject,
        "name": name.strip()[:200] if isinstance(name, str) else "",
        "email": email.strip()[:320] if isinstance(email, str) else "",
    }


def _obtener_o_crear_identidad(claims):
    identidad = (
        ExternalIdentity.objects.select_related("user")
        .filter(issuer=claims["issuer"], subject=claims["subject"])
        .first()
    )
    if identidad is not None:
        identidad.email = claims["email"]
        identidad.save(update_fields=["email", "updated_at"])
        return identidad

    User = get_user_model()
    username = "auth0_" + hashlib.sha256(
        f'{claims["issuer"]}\0{claims["subject"]}'.encode("utf-8")
    ).hexdigest()
    with transaction.atomic():
        usuario = User(username=username)
        usuario.set_unusable_password()
        usuario.save()
        identidad = ExternalIdentity.objects.create(
            user=usuario,
            issuer=claims["issuer"],
            subject=claims["subject"],
            name=claims["name"],
            email=claims["email"],
        )
        suscriptores = Group.objects.get(name="usuario_suscriptor")
        usuario.groups.add(suscriptores)
    return identidad


@require_GET
def iniciar_sesion(request: HttpRequest):
    destino = _destino_interno(request, request.GET.get("next"))
    if destino is None:
        request.session.pop("auth0_redirect_after_login", None)
    else:
        request.session["auth0_redirect_after_login"] = destino

    try:
        servicio = get_auth0_service()
        return servicio.authorize_redirect(
            request,
            request.build_absolute_uri(reverse("consultas:callback")),
        )
    except Auth0ConfigurationError:
        logger.warning("auth_login_failed code=configuration")
        return HttpResponse(
            "El inicio de sesión no está configurado. Inténtalo más tarde.",
            status=503,
        )
    except Auth0ProviderError:
        logger.warning("auth_login_failed code=provider_unavailable")
        return HttpResponse(
            "El proveedor de identidad no está disponible. Inténtalo más tarde.",
            status=503,
        )


@require_GET
def callback_auth0(request: HttpRequest):
    if request.GET.get("error"):
        logger.warning("auth_callback_failed code=cancelled")
        return HttpResponse(
            "El inicio de sesión no se completó. Puedes intentarlo de nuevo.",
            status=400,
        )

    try:
        token = get_auth0_service().authorize_access_token(request)
        claims = _identidad_verificada(token)
    except Auth0CancelledError:
        logger.warning("auth_callback_failed code=cancelled")
        return HttpResponse(
            "El inicio de sesión no se completó. Puedes intentarlo de nuevo.",
            status=400,
        )
    except Auth0StateError:
        logger.warning("auth_callback_failed code=invalid_state")
        return HttpResponse(
            "La respuesta de autenticación no es válida. Vuelve a iniciar sesión.",
            status=400,
        )
    except Auth0ConfigurationError:
        logger.warning("auth_callback_failed code=configuration")
        return HttpResponse(
            "El inicio de sesión no está configurado. Inténtalo más tarde.",
            status=503,
        )
    except Auth0AuthenticationError:
        logger.warning("auth_callback_failed code=invalid_identity")
        return HttpResponse(
            "No se pudo validar la identidad. Vuelve a intentarlo.",
            status=401,
        )
    except Auth0ProviderError:
        logger.warning("auth_callback_failed code=provider_unavailable")
        return HttpResponse(
            "El proveedor de identidad no está disponible. Inténtalo más tarde.",
            status=503,
        )

    try:
        identidad = _obtener_o_crear_identidad(claims)
    except (EncryptionConfigurationError, EncryptedValueError):
        return _error_proteccion_no_disponible()
    usuario = identidad.user
    if not usuario.is_active:
        logger.warning("auth_callback_failed code=inactive_account")
        return HttpResponse(
            "La cuenta no tiene acceso activo. Contacta al administrador.",
            status=403,
        )

    auth_login(request, usuario)
    logger.info("auth_callback_succeeded")
    destino = _destino_interno(
        request,
        request.session.pop("auth0_redirect_after_login", None),
    )
    if destino is not None:
        return redirect(destino)
    if not identidad.institution.strip():
        return redirect("consultas:perfil")
    return redirect("consultas:inicio")


@require_POST
def cerrar_sesion(request: HttpRequest):
    return_to = request.build_absolute_uri("/")
    try:
        url_cierre = get_auth0_service().logout_url(return_to)
    except (Auth0ConfigurationError, Auth0ProviderError):
        auth_logout(request)
        logger.warning("auth_logout_failed code=provider_unavailable")
        return HttpResponse(
            "La sesión local terminó, pero no se pudo contactar al proveedor.",
            status=503,
        )

    auth_logout(request)
    logger.info("auth_logout_succeeded")
    return redirect(url_cierre)


@require_http_methods(["GET", "POST"])
def perfil(request: HttpRequest):
    if not request.user.is_authenticated:
        return redirect(f"{reverse('consultas:login')}?next={request.path}")
    if not request.user.is_active:
        return _respuesta_error(
            "cuenta_inactiva",
            "La cuenta no tiene acceso activo.",
            403,
        )

    try:
        identidad = request.user.external_identity
    except ExternalIdentity.DoesNotExist:
        return _respuesta_error(
            "identidad_no_disponible",
            "No se encontró el perfil de identidad.",
            403,
        )
    except (EncryptionConfigurationError, EncryptedValueError):
        return _error_proteccion_no_disponible()

    if request.method == "GET":
        return render(request, "consultas/perfil.html", {"identidad": identidad})

    try:
        datos = json.loads(request.body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return _respuesta_error("json_invalido", "Envía JSON válido.", 400)
    if (
        not isinstance(datos, dict)
        or set(datos) != {"institution"}
        or not isinstance(datos["institution"], str)
    ):
        return _respuesta_error(
            "perfil_invalido",
            "Completa una institución válida.",
            400,
        )

    institucion = datos["institution"].strip()
    if not institucion or len(institucion) > 200:
        return _respuesta_error(
            "perfil_invalido",
            "La institución debe tener entre 1 y 200 caracteres.",
            400,
        )

    try:
        ensure_encryption_available()
    except EncryptionConfigurationError:
        return _error_proteccion_no_disponible()

    identidad.institution = institucion
    try:
        identidad.save(update_fields=["institution", "updated_at"])
    except (EncryptionConfigurationError, EncryptedValueError):
        return _error_proteccion_no_disponible()
    return JsonResponse({"ok": True})
