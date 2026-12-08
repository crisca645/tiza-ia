from django.urls import path

from consultas import auth_views, documentos_views, payments_views, views

app_name = "consultas"

urlpatterns = [
    path("login/", auth_views.iniciar_sesion, name="login"),
    path("callback/", auth_views.callback_auth0, name="callback"),
    path("logout/", auth_views.cerrar_sesion, name="logout"),
    path("cuenta/perfil/", auth_views.perfil, name="perfil"),
    path("suscripciones/", payments_views.catalogo_planes, name="planes"),
    path(
        "suscripciones/pagos/iniciar/<slug:plan_slug>/",
        payments_views.iniciar_pago,
        name="iniciar_pago",
    ),
    path(
        "suscripciones/pagos/simulador/<str:referencia>/",
        payments_views.simulador_pago,
        name="simulador_pago",
    ),
    path(
        "suscripciones/pagos/retorno/",
        payments_views.retorno_pago,
        name="retorno_pago",
    ),
    path(
        "suscripciones/pagos/confirmacion/",
        payments_views.confirmacion_payu,
        name="confirmacion_payu",
    ),
    path("documentos/", documentos_views.pagina_documentos, name="documentos"),
    path("api/documentos/", documentos_views.api_documentos, name="api_documentos"),
    path("", views.pagina_consulta, name="inicio"),
    path("api/consultas/", views.api_consultas, name="api_consultas"),
    path(
        "consultas/<uuid:conversation_id>/eliminar/",
        views.eliminar_conversacion,
        name="eliminar_conversacion",
    ),
]
