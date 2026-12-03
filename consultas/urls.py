from django.urls import path

from consultas import views

app_name = "consultas"

urlpatterns = [
    path("", views.pagina_consulta, name="inicio"),
    path("api/consultas/", views.api_consultas, name="api_consultas"),
]
