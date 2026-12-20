import pytest

from smartlogistics.security import (
    LoginRateLimiter,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip_and_salt() -> None:
    first = hash_password("Correct-Horse-9")
    second = hash_password("Correct-Horse-9")
    assert first != second  # random salt
    assert first.startswith("scrypt$")
    assert verify_password("Correct-Horse-9", first)
    assert not verify_password("wrong-password", first)


def test_malformed_hash_is_rejected() -> None:
    assert not verify_password("anything", "not-a-hash")
    assert not verify_password("anything", "bcrypt$1$2$3$4$5")


def test_short_password_is_refused() -> None:
    with pytest.raises(ValueError):
        hash_password("short")


def test_token_roundtrip_and_tampering() -> None:
    token = create_access_token(7, "MANAGER", 2, "s" * 48, ttl_minutes=5)
    claims = decode_access_token(token, "s" * 48)
    assert claims is not None and claims["sub"] == "7" and claims["agency_id"] == 2
    assert decode_access_token(token, "another-secret" * 4) is None
    assert decode_access_token(token + "x", "s" * 48) is None


def test_expired_token_is_rejected() -> None:
    token = create_access_token(7, "ADMIN", None, "s" * 48, ttl_minutes=-1)
    assert decode_access_token(token, "s" * 48) is None


def test_rate_limiter_blocks_after_max_failures() -> None:
    limiter = LoginRateLimiter(max_attempts=3, window_seconds=60)
    for _ in range(3):
        assert not limiter.is_blocked("a@b.c|1.2.3.4")
        limiter.register_failure("a@b.c|1.2.3.4")
    assert limiter.is_blocked("a@b.c|1.2.3.4")
    assert not limiter.is_blocked("other@b.c|1.2.3.4")
    limiter.reset("a@b.c|1.2.3.4")
    assert not limiter.is_blocked("a@b.c|1.2.3.4")
