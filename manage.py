#!/usr/bin/env python
"""Utilidad de línea de comandos para las tareas administrativas de Django."""

import os
import sys


def main():
    """Ejecuta los comandos administrativos del proyecto."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "No se pudo importar Django. Compruebe que esté instalado "
            "en el entorno virtual activo."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
