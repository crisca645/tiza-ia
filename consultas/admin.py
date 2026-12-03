from django.contrib.admin import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group


def puede_gestionar_cuentas(usuario):
    return (
        usuario.is_authenticated
        and usuario.is_active
        and usuario.is_staff
        and usuario.groups.filter(name="administrador").exists()
        and usuario.has_perm("consultas.manage_accounts")
    )


class TizaAdminSite(AdminSite):
    site_header = "Administración de Tiza.ia"
    site_title = "Administración de Tiza.ia"
    index_title = "Gestión de cuentas"

    def has_permission(self, request):
        return puede_gestionar_cuentas(request.user)


class UsuarioAdmin(UserAdmin):
    fieldsets = (
        (None, {"fields": ("username",)}),
        ("Acceso", {"fields": ("is_active", "groups")}),
    )
    add_fieldsets = ()
    readonly_fields = ("username",)
    filter_horizontal = ("groups",)
    list_display = ("username", "is_active", "is_staff", "mostrar_rol")
    list_filter = ("is_active", "groups")
    ordering = ("username",)
    search_fields = ("username",)

    def mostrar_rol(self, objeto):
        return ", ".join(
            objeto.groups.order_by("name").values_list("name", flat=True)
        )

    mostrar_rol.short_description = "Rol"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return puede_gestionar_cuentas(request.user) and (
            obj is None or obj.pk != request.user.pk
        )

    def has_view_permission(self, request, obj=None):
        return puede_gestionar_cuentas(request.user) and (
            obj is None or obj.pk != request.user.pk
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).filter(
            external_identity__isnull=False
        )

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "groups":
            kwargs["queryset"] = Group.objects.filter(
                name__in=("usuario_suscriptor", "administrador")
            )
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        usuario = form.instance
        tiene_rol_admin = usuario.groups.filter(name="administrador").exists()
        if usuario.is_staff != tiene_rol_admin:
            usuario.is_staff = tiene_rol_admin
            usuario.save(update_fields=["is_staff"])


tiza_admin_site = TizaAdminSite(name="admin")
tiza_admin_site.register(get_user_model(), UsuarioAdmin)
