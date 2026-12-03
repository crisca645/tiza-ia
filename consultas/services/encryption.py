from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings


ENCRYPTION_PREFIX = "enc:v1:"


class EncryptionConfigurationError(RuntimeError):
    pass


class EncryptedValueError(RuntimeError):
    pass


def _cipher():
    clave_activa = getattr(settings, "ENCRYPTION_KEY", "")
    if not clave_activa:
        raise EncryptionConfigurationError(
            "La protección criptográfica no está disponible."
        )

    claves_anteriores = getattr(settings, "ENCRYPTION_OLD_KEYS", ())
    if isinstance(claves_anteriores, str):
        claves_anteriores = tuple(
            clave.strip()
            for clave in claves_anteriores.split(",")
            if clave.strip()
        )

    try:
        return MultiFernet(
            [Fernet(clave_activa), *(Fernet(clave) for clave in claves_anteriores)]
        )
    except (TypeError, ValueError):
        raise EncryptionConfigurationError(
            "La configuración criptográfica no es válida."
        ) from None


def encrypt_value(value):
    if not isinstance(value, str):
        raise EncryptedValueError("El valor protegido debe ser texto.")

    token = _cipher().encrypt(value.encode("utf-8"))
    return ENCRYPTION_PREFIX + token.decode("ascii")


def decrypt_value(value):
    if not isinstance(value, str) or not value.startswith(ENCRYPTION_PREFIX):
        raise EncryptedValueError("El valor protegido no tiene un formato válido.")

    try:
        token = value[len(ENCRYPTION_PREFIX) :].encode("ascii")
        return _cipher().decrypt(token).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError, UnicodeEncodeError):
        raise EncryptedValueError(
            "No se pudo recuperar el valor protegido."
        ) from None


def rotate_value(value):
    if not isinstance(value, str) or not value.startswith(ENCRYPTION_PREFIX):
        raise EncryptedValueError("El valor protegido no tiene un formato válido.")

    try:
        token = value[len(ENCRYPTION_PREFIX) :].encode("ascii")
        token_rotado = _cipher().rotate(token)
    except (InvalidToken, UnicodeEncodeError):
        raise EncryptedValueError(
            "No se pudo rotar el valor protegido."
        ) from None

    return ENCRYPTION_PREFIX + token_rotado.decode("ascii")


def ensure_encryption_available():
    cifrador = _cipher()
    prueba = cifrador.encrypt(b"verificacion-interna")
    try:
        cifrador.decrypt(prueba)
    except InvalidToken:
        raise EncryptionConfigurationError(
            "La configuración criptográfica no está disponible."
        ) from None
