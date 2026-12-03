from django.core.validators import MaxLengthValidator
from django.db import models

from consultas.services.encryption import decrypt_value, encrypt_value


class EncryptedTextField(models.TextField):
    def from_db_value(self, value, expression, connection):
        if value is None or value == "":
            return value
        return decrypt_value(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        return encrypt_value(value)


class EncryptedCharField(models.CharField):
    def __init__(self, *args, clear_max_length=200, **kwargs):
        self.clear_max_length = clear_max_length
        super().__init__(*args, **kwargs)

    @property
    def validators(self):
        return [
            *super().validators,
            MaxLengthValidator(self.clear_max_length),
        ]

    def from_db_value(self, value, expression, connection):
        if value is None or value == "":
            return value
        return decrypt_value(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None or value == "":
            return value
        return encrypt_value(value)

    def formfield(self, **kwargs):
        kwargs["max_length"] = self.clear_max_length
        return super().formfield(**kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["clear_max_length"] = self.clear_max_length
        return name, path, args, kwargs
