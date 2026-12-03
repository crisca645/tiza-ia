from django.apps import AppConfig


def configurar_grupos_y_permisos(sender, using, **kwargs):
    from django.contrib.auth.models import Group, Permission

    permisos = {
        "usuario_suscriptor": ["use_consultas"],
        "administrador": ["use_consultas", "manage_accounts"],
    }

    for nombre_grupo, codigos in permisos.items():
        grupo, _ = Group.objects.using(using).get_or_create(name=nombre_grupo)
        permisos_grupo = Permission.objects.using(using).filter(
            content_type__app_label="consultas",
            codename__in=codigos,
        )
        if permisos_grupo.count() != len(codigos):
            raise RuntimeError(
                f"No se pudieron cargar todos los permisos del grupo {nombre_grupo}."
            )
        grupo.permissions.set(permisos_grupo)


class ConsultasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "consultas"

    def ready(self):
        from django.db.models.signals import post_migrate

        post_migrate.connect(
            configurar_grupos_y_permisos,
            sender=self,
            dispatch_uid="consultas.configurar_grupos_y_permisos",
        )
