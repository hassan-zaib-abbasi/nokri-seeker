import pytest
from pydantic import SecretStr

from app.core.auth import Principal
from app.core.crypto import DecryptionError, SecretBox, generate_key
from app.core.errors import AuthenticationError
from app.core.modules import ModuleConfigurationError, ModuleManifest, select_enabled
from app.core.registry import Registry
from app.core.security.passwords import PasswordHasher, PasswordPolicy
from app.core.security.tokens import AccessTokenCodec

POLICY = PasswordPolicy(
    min_length=10, require_upper=True, require_lower=True, require_digit=True, require_symbol=True
)


def _codec(ttl_minutes: int = 5, audience: str = "web") -> AccessTokenCodec:
    return AccessTokenCodec("x" * 40, "HS256", "issuer", audience, ttl_minutes)


def test_password_policy_reports_every_missing_rule() -> None:
    assert len(POLICY.violations("abc")) == 4
    assert POLICY.violations("Good-Pass-123") == []


def test_generated_password_satisfies_policy() -> None:
    for _ in range(20):
        assert POLICY.violations(POLICY.generate(16)) == []


def test_password_hasher_roundtrip() -> None:
    hasher = PasswordHasher(1, 8, 1)
    hashed = hasher.hash("secret-value")
    assert hasher.verify(hashed, "secret-value")
    assert not hasher.verify(hashed, "other")
    assert not hasher.verify("not-a-hash", "secret-value")


def test_access_token_roundtrip_and_rejections() -> None:
    issued = _codec().issue("user-1", 3)
    claims = _codec().decode(issued.token)
    assert (claims.user_id, claims.token_version) == ("user-1", 3)

    with pytest.raises(AuthenticationError):
        _codec(audience="other").decode(issued.token)
    with pytest.raises(AuthenticationError):
        _codec().decode(issued.token + "tampered")


def test_expired_access_token() -> None:
    issued = _codec(ttl_minutes=-1).issue("user-1", 0)
    with pytest.raises(AuthenticationError) as caught:
        _codec().decode(issued.token)
    assert caught.value.code == "token_expired"


def test_secret_box_encrypts_and_supports_rotation() -> None:
    old_key, new_key = SecretStr(generate_key()), SecretStr(generate_key())
    old_box = SecretBox([old_key])
    token = old_box.encrypt("app-password")
    assert token != "app-password"

    rotated_box = SecretBox([new_key, old_key])
    assert rotated_box.decrypt(token) == "app-password"
    with pytest.raises(DecryptionError):
        SecretBox([new_key]).decrypt(token)
    assert SecretBox([new_key]).decrypt(rotated_box.rotate(token)) == "app-password"


def test_module_selection_rules() -> None:
    manifests = [
        ModuleManifest(name="core", required=True),
        ModuleManifest(name="jobs", depends_on=["core"]),
        ModuleManifest(name="alerts", depends_on=["jobs"]),
    ]
    assert [m.name for m in select_enabled(manifests, ["alerts"])] == ["core", "jobs"]
    with pytest.raises(ModuleConfigurationError):
        select_enabled(manifests, ["core"])
    with pytest.raises(ModuleConfigurationError):
        select_enabled(manifests, ["jobs"])
    with pytest.raises(ModuleConfigurationError):
        select_enabled(manifests, ["missing"])


def test_registry_rejects_duplicates_and_unknown_keys() -> None:
    registry: Registry[type] = Registry("adapter")
    registry.register("a")(int)
    with pytest.raises(ValueError):
        registry.register("a")(str)
    with pytest.raises(LookupError):
        registry.get("b")
    assert registry.keys() == ["a"]


def test_wildcard_permission() -> None:
    admin = Principal("1", "a@b.co", frozenset({"admin"}), frozenset({"*"}), False)
    user = Principal("2", "c@d.co", frozenset({"user"}), frozenset({"jobs:read"}), False)
    assert admin.has_permission("anything:at_all")
    assert user.has_permission("jobs:read")
    assert not user.has_permission("users:manage")
