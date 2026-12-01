import secrets
import string
from dataclasses import dataclass

from argon2 import PasswordHasher as Argon2Hasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.errors import ValidationAppError


class PasswordHasher:
    def __init__(self, time_cost: int, memory_cost_kib: int, parallelism: int) -> None:
        self._hasher = Argon2Hasher(
            time_cost=time_cost, memory_cost=memory_cost_kib, parallelism=parallelism
        )

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, password_hash: str) -> bool:
        return self._hasher.check_needs_rehash(password_hash)


@dataclass(frozen=True)
class PasswordPolicy:
    min_length: int
    require_upper: bool
    require_lower: bool
    require_digit: bool
    require_symbol: bool

    def violations(self, password: str) -> list[str]:
        rules = [
            (len(password) >= self.min_length, f"at least {self.min_length} characters"),
            (not self.require_upper or any(c.isupper() for c in password), "an uppercase letter"),
            (not self.require_lower or any(c.islower() for c in password), "a lowercase letter"),
            (not self.require_digit or any(c.isdigit() for c in password), "a digit"),
            (
                not self.require_symbol or any(c in string.punctuation for c in password),
                "a symbol",
            ),
        ]
        return [message for passed, message in rules if not passed]

    def enforce(self, password: str) -> None:
        missing = self.violations(password)
        if missing:
            raise ValidationAppError(
                "Password does not meet the policy",
                code="weak_password",
                details={"requires": missing},
            )

    def generate(self, length: int) -> str:
        pools = [string.ascii_uppercase, string.ascii_lowercase, string.digits, "!@#$%^&*-_=+"]
        alphabet = "".join(pools)
        while True:
            candidate = "".join(secrets.choice(alphabet) for _ in range(length))
            if not self.violations(candidate) and all(
                any(c in pool for c in candidate) for pool in pools
            ):
                return candidate
