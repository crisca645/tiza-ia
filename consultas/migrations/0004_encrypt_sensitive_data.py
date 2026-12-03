import consultas.fields
from django.db import migrations, models, transaction

from consultas.services.encryption import (
    ENCRYPTION_PREFIX,
    EncryptedValueError,
    ensure_encryption_available,
    decrypt_value,
    encrypt_value,
)


def _transformar_filas(modelo, campos, transformar, alias):
    administrador = modelo.objects.using(alias)
    ultimo_id = None
    while True:
        consulta = administrador.order_by("pk")
        if ultimo_id is not None:
            consulta = consulta.filter(pk__gt=ultimo_id)
        lote = list(
            consulta.values_list("pk", *campos)[:200]
        )
        if not lote:
            return

        for fila in lote:
            identificador, *valores = fila
            actualizaciones = {}
            for campo, valor in zip(campos, valores):
                nuevo_valor = transformar(valor)
                if nuevo_valor != valor:
                    actualizaciones[campo] = nuevo_valor
            if actualizaciones:
                administrador.filter(pk=identificador).update(**actualizaciones)
        ultimo_id = lote[-1][0]


def _cifrar_heredado(valor):
    if not valor:
        return valor
    if valor.startswith(ENCRYPTION_PREFIX):
        decrypt_value(valor)
        return valor
    return encrypt_value(valor)


def _descifrar_protegido(valor):
    if not valor or not valor.startswith(ENCRYPTION_PREFIX):
        return valor
    return decrypt_value(valor)


def _hay_datos(modelo, campos, alias, cifrados=False):
    administrador = modelo.objects.using(alias)
    for campo in campos:
        consulta = administrador.exclude(**{campo: ""})
        if cifrados:
            consulta = consulta.filter(**{f"{campo}__startswith": ENCRYPTION_PREFIX})
        if consulta.exists():
            return True
    return False


def cifrar_datos_existentes(apps, schema_editor):
    alias = schema_editor.connection.alias
    identidad = apps.get_model("consultas", "ExternalIdentity")
    mensaje = apps.get_model("consultas", "Message")
    campos_identidad = ("name", "institution")
    campos_mensaje = ("content",)

    if not (
        _hay_datos(identidad, campos_identidad, alias)
        or _hay_datos(mensaje, campos_mensaje, alias)
    ):
        return

    ensure_encryption_available()
    with transaction.atomic(using=alias):
        _transformar_filas(
            identidad,
            campos_identidad,
            _cifrar_heredado,
            alias,
        )
        _transformar_filas(
            mensaje,
            campos_mensaje,
            _cifrar_heredado,
            alias,
        )


def descifrar_datos_existentes(apps, schema_editor):
    alias = schema_editor.connection.alias
    identidad = apps.get_model("consultas", "ExternalIdentity")
    mensaje = apps.get_model("consultas", "Message")
    campos_identidad = ("name", "institution")
    campos_mensaje = ("content",)

    if not (
        _hay_datos(identidad, campos_identidad, alias, cifrados=True)
        or _hay_datos(mensaje, campos_mensaje, alias, cifrados=True)
    ):
        return

    ensure_encryption_available()
    with transaction.atomic(using=alias):
        _transformar_filas(
            identidad,
            campos_identidad,
            _descifrar_protegido,
            alias,
        )
        _transformar_filas(
            mensaje,
            campos_mensaje,
            _descifrar_protegido,
            alias,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("consultas", "0003_finalize_user_ownership"),
    ]

    operations = [
        migrations.AlterField(
            model_name="externalidentity",
            name="name",
            field=models.CharField(
                blank=True,
                max_length=1200,
            ),
        ),
        migrations.AlterField(
            model_name="externalidentity",
            name="institution",
            field=models.CharField(
                blank=True,
                max_length=1200,
            ),
        ),
        migrations.RunPython(
            cifrar_datos_existentes,
            descifrar_datos_existentes,
        ),
        migrations.AlterField(
            model_name="externalidentity",
            name="name",
            field=consultas.fields.EncryptedCharField(
                blank=True,
                clear_max_length=200,
                max_length=1200,
            ),
        ),
        migrations.AlterField(
            model_name="externalidentity",
            name="institution",
            field=consultas.fields.EncryptedCharField(
                blank=True,
                clear_max_length=200,
                max_length=1200,
            ),
        ),
        migrations.AlterField(
            model_name="message",
            name="content",
            field=consultas.fields.EncryptedTextField(),
        ),
    ]
