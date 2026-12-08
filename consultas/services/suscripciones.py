"""Consultas sobre el estado de las suscripciones de una cuenta.

El acceso se decide por las fechas del periodo (inicio y fin), no por el
campo ``status``: un periodo encolado (``scheduled``) concede acceso cuando
llega su fecha de inicio, sin necesidad de un proceso que lo active.
"""
from datetime import timedelta

from django.utils import timezone

from consultas.models import Subscription

DIAS_AVISO_VENCIMIENTO = 7


def _periodos_en_curso(usuario, ahora):
    return Subscription.objects.filter(
        user=usuario,
        starts_at__lte=ahora,
        ends_at__gt=ahora,
    )


def suscripcion_vigente(usuario, ahora=None):
    """Periodo en curso; si hay varios, el del plan de mayor precio."""
    ahora = ahora or timezone.now()
    return (
        _periodos_en_curso(usuario, ahora)
        .select_related("plan")
        .order_by("-plan__price", "-ends_at")
        .first()
    )


def siguiente_suscripcion(usuario, ahora=None):
    ahora = ahora or timezone.now()
    return (
        Subscription.objects.filter(user=usuario, starts_at__gt=ahora)
        .select_related("plan")
        .order_by("starts_at")
        .first()
    )


def tiene_suscripcion_vigente(usuario, ahora=None):
    ahora = ahora or timezone.now()
    return _periodos_en_curso(usuario, ahora).exists()


def tiene_plan(usuario, slug, ahora=None):
    ahora = ahora or timezone.now()
    return _periodos_en_curso(usuario, ahora).filter(plan__slug=slug).exists()


def estado_suscripcion(usuario, ahora=None):
    """Datos para mostrar al usuario su plan, su vencimiento y el siguiente."""
    ahora = ahora or timezone.now()
    vigente = suscripcion_vigente(usuario, ahora)
    siguiente = siguiente_suscripcion(usuario, ahora)
    dias_restantes = None
    vence_pronto = False
    if vigente is not None:
        segundos = (vigente.ends_at - ahora).total_seconds()
        dias_restantes = max(0, int((segundos + 86399) // 86400))
        continua = siguiente is not None and siguiente.starts_at <= vigente.ends_at
        vence_pronto = (
            vigente.ends_at - ahora <= timedelta(days=DIAS_AVISO_VENCIMIENTO)
            and not continua
        )
    return {
        "vigente": vigente,
        "siguiente": siguiente,
        "dias_restantes": dias_restantes,
        "vence_pronto": vence_pronto,
    }
