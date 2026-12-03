from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections, transaction

from consultas.models import ExternalIdentity, Message
from consultas.services.encryption import (
    EncryptedValueError,
    EncryptionConfigurationError,
    ensure_encryption_available,
    rotate_value,
)


def _rotar_columna(modelo, nombre_campo, alias):
    conexion = connections[alias]
    tabla = conexion.ops.quote_name(modelo._meta.db_table)
    columna_id = conexion.ops.quote_name(modelo._meta.pk.column)
    columna_valor = conexion.ops.quote_name(
        modelo._meta.get_field(nombre_campo).column
    )
    cantidad = 0

    with conexion.cursor() as lectura, conexion.cursor() as escritura:
        lectura.execute(
            f"SELECT {columna_id}, {columna_valor} FROM {tabla}"
        )
        while lote := lectura.fetchmany(200):
            for identificador, valor in lote:
                if not valor:
                    continue
                token_rotado = rotate_value(valor)
                escritura.execute(
                    f"UPDATE {tabla} SET {columna_valor} = %s "
                    f"WHERE {columna_id} = %s",
                    [token_rotado, identificador],
                )
                cantidad += 1
    return cantidad


class Command(BaseCommand):
    help = "Reescribe los campos cifrados usando la clave activa."

    def handle(self, *args, **options):
        alias = DEFAULT_DB_ALIAS
        try:
            ensure_encryption_available()
            with transaction.atomic(using=alias):
                cantidad = sum(
                    _rotar_columna(modelo, campo, alias)
                    for modelo, campo in (
                        (ExternalIdentity, "name"),
                        (ExternalIdentity, "institution"),
                        (Message, "content"),
                    )
                )
        except (EncryptionConfigurationError, EncryptedValueError) as error:
            raise CommandError(str(error)) from None

        self.stdout.write(f"Campos protegidos rotados: {cantidad}")
