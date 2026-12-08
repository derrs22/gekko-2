"""Secret-reference boundary for local development."""
from __future__ import annotations

import os
import re
from typing import Protocol

from .models import SecretReference


_ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{1,127}$")


class SecretValue:
    __slots__ = ("__value",)

    def __init__(self, value: str) -> None:
        if not value:
            raise ValueError("secret value is empty")
        self.__value = value

    def reveal(self) -> str:
        return self.__value

    def __repr__(self) -> str:
        return "SecretValue([REDACTED])"

    __str__ = __repr__


class SecretResolver(Protocol):
    def resolve(self, reference: SecretReference) -> SecretValue: ...


class EnvironmentSecretResolver:
    """Resolve an explicit environment-variable reference.

    This adapter is for local/self-hosted use. Cloud deployments should supply
    a platform secret resolver implementing the same protocol.
    """

    def resolve(self, reference: SecretReference) -> SecretValue:
        if not _ENV_NAME.fullmatch(reference.key_id):
            raise ValueError("environment secret key_id must be an uppercase variable name")
        value = os.environ.get(reference.key_id)
        if not value:
            raise KeyError(f"secret is not configured for provider {reference.provider_id}")
        return SecretValue(value)
