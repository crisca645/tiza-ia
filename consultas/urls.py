from django.urls import path

from consultas import auth_views, views

app_name = "consultas"

urlpatterns = [
    path("login/", auth_views.iniciar_sesion, name="login"),
    path("callback/", auth_views.callback_auth0, name="callback"),
    path("logout/", auth_views.cerrar_sesion, name="logout"),
    path("cuenta/perfil/", auth_views.perfil, name="perfil"),
    path("", views.pagina_consulta, name="inicio"),
    path("api/consultas/", views.api_consultas, name="api_consultas"),
]
