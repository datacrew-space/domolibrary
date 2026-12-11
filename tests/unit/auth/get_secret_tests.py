"""get_secret: one way to read a secret by name.

Seam: ``get_secret`` with a fake dict-backed provider.
"""

import functools
import os

import pytest

from domolibrary.auth.secrets_provider import (
    RecursiveSecretsProviderError,
    SecretNotFoundError,
    get_secret,
)
from domolibrary.base.exceptions import AuthError

# A fake .env line for fixtures; not a secret.
DOTENV_LINE = "DOMOLIBRARY_TEST_SECRET=from-dotenv\n"  # pragma: allowlist secret


def fake_provider(name: str) -> str | None:
    return {"DOMO_ACCESS_TOKEN": "from-fake"}.get(name)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A fresh repo checkout as cwd, with no provider configured."""
    (tmp_path / ".git").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DOMOLIBRARY_SECRETS_PROVIDER", raising=False)
    return tmp_path


def test_default_provider_reads_process_environment(repo, monkeypatch):
    monkeypatch.setenv("DOMOLIBRARY_TEST_SECRET", "from-env")

    assert get_secret("DOMOLIBRARY_TEST_SECRET") == "from-env"


def test_default_provider_reads_repo_root_dotenv(repo, monkeypatch):
    monkeypatch.delenv("DOMOLIBRARY_TEST_SECRET", raising=False)
    (repo / ".env").write_text(DOTENV_LINE)
    nested = repo / "projects" / "deep"
    nested.mkdir(parents=True)
    monkeypatch.chdir(nested)

    assert get_secret("DOMOLIBRARY_TEST_SECRET") == "from-dotenv"


def test_environment_beats_dotenv(repo, monkeypatch):
    monkeypatch.setenv("DOMOLIBRARY_TEST_SECRET", "from-env")
    (repo / ".env").write_text(DOTENV_LINE)

    assert get_secret("DOMOLIBRARY_TEST_SECRET") == "from-env"


def test_default_provider_does_not_load_dotenv_into_environment(repo, monkeypatch):
    monkeypatch.delenv("DOMOLIBRARY_TEST_SECRET", raising=False)
    (repo / ".env").write_text(DOTENV_LINE)

    get_secret("DOMOLIBRARY_TEST_SECRET")

    assert "DOMOLIBRARY_TEST_SECRET" not in os.environ


def test_default_provider_missing_secret_names_default_provider(repo, monkeypatch):
    monkeypatch.delenv("DOMOLIBRARY_TEST_SECRET", raising=False)

    with pytest.raises(SecretNotFoundError) as exc_info:
        get_secret("DOMOLIBRARY_TEST_SECRET")

    assert (
        exc_info.value.provider_name == "domolibrary.auth.secrets_provider:env_provider"
    )


def other_fake_provider(name: str) -> str | None:
    return {"DOMO_ACCESS_TOKEN": "from-other-fake"}.get(name)


def test_configured_dotted_path_is_loaded(repo, monkeypatch):
    monkeypatch.setenv("DOMO_ACCESS_TOKEN", "from-env")
    monkeypatch.setenv("DOMOLIBRARY_SECRETS_PROVIDER", f"{__name__}:fake_provider")

    assert get_secret("DOMO_ACCESS_TOKEN") == "from-fake"


def test_configured_dotted_path_can_live_in_dotenv(repo, monkeypatch):
    (repo / ".env").write_text(
        f"DOMOLIBRARY_SECRETS_PROVIDER={__name__}:fake_provider\n"
    )

    assert get_secret("DOMO_ACCESS_TOKEN") == "from-fake"


def test_missing_secret_names_configured_provider(repo, monkeypatch):
    monkeypatch.setenv("DOMOLIBRARY_SECRETS_PROVIDER", f"{__name__}:fake_provider")

    with pytest.raises(SecretNotFoundError) as exc_info:
        get_secret("NOT_A_REAL_SECRET")

    assert exc_info.value.provider_name == f"{__name__}:fake_provider"


def test_explicit_provider_wins_over_configured_provider(repo, monkeypatch):
    monkeypatch.setenv("DOMOLIBRARY_SECRETS_PROVIDER", f"{__name__}:fake_provider")

    assert (
        get_secret("DOMO_ACCESS_TOKEN", provider=other_fake_provider)
        == "from-other-fake"
    )


@pytest.mark.parametrize("dotted_path", ["no_colon_here", ":fake_provider", "module:"])
def test_malformed_configured_path_raises_value_error(repo, monkeypatch, dotted_path):
    monkeypatch.setenv("DOMOLIBRARY_SECRETS_PROVIDER", dotted_path)

    with pytest.raises(ValueError, match="DOMOLIBRARY_SECRETS_PROVIDER"):
        get_secret("DOMO_ACCESS_TOKEN")


NOT_CALLABLE = "a string"


def test_configured_path_to_non_callable_raises_type_error(repo, monkeypatch):
    monkeypatch.setenv("DOMOLIBRARY_SECRETS_PROVIDER", f"{__name__}:NOT_CALLABLE")

    with pytest.raises(TypeError, match="DOMOLIBRARY_SECRETS_PROVIDER"):
        get_secret("DOMO_ACCESS_TOKEN")


def test_explicit_provider_wins_over_environment(monkeypatch):
    monkeypatch.setenv("DOMO_ACCESS_TOKEN", "from-env")

    assert get_secret("DOMO_ACCESS_TOKEN", provider=fake_provider) == "from-fake"


def test_missing_secret_raises_named_error_naming_provider_and_key():
    with pytest.raises(SecretNotFoundError) as exc_info:
        get_secret("NOT_A_REAL_SECRET", provider=fake_provider)

    err = exc_info.value
    assert err.secret_name == "NOT_A_REAL_SECRET"  # pragma: allowlist secret
    assert err.provider_name == f"{__name__}:fake_provider"
    message = str(err)
    assert "NOT_A_REAL_SECRET" in message
    assert f"{__name__}:fake_provider" in message
    assert "secrets provider" in message


def test_missing_secret_is_an_auth_error():
    with pytest.raises(AuthError):
        get_secret("NOT_A_REAL_SECRET", provider=fake_provider)


def test_empty_value_counts_as_missing():
    with pytest.raises(SecretNotFoundError):
        get_secret("EMPTY", provider=lambda name: "")


FAKE_SECRETS = {"OTHER_KEY": "canary-value-must-not-leak"}


class CallableProvider:
    def __call__(self, name: str) -> str | None:
        return FAKE_SECRETS.get(name)


@pytest.mark.parametrize(
    ("provider", "expected_name"),
    [
        (FAKE_SECRETS.get, "dict.get"),
        (functools.partial(dict.get, FAKE_SECRETS), "dict.get"),
        (CallableProvider(), f"{__name__}:CallableProvider"),
    ],
)
def test_missing_secret_error_never_contains_provider_secrets(provider, expected_name):
    with pytest.raises(SecretNotFoundError) as exc_info:
        get_secret("NOT_A_REAL_SECRET", provider=provider)

    err = exc_info.value
    assert err.provider_name == expected_name
    for rendered in (str(err), repr(err), err.provider_name):
        assert "canary-value-must-not-leak" not in rendered


def test_empty_environment_value_falls_through_to_dotenv(repo, monkeypatch):
    monkeypatch.setenv("DOMOLIBRARY_TEST_SECRET", "")
    (repo / ".env").write_text(DOTENV_LINE)

    assert get_secret("DOMOLIBRARY_TEST_SECRET") == "from-dotenv"


def test_configured_provider_pointing_at_get_secret_raises_named_error(
    repo, monkeypatch
):
    monkeypatch.setenv(
        "DOMOLIBRARY_SECRETS_PROVIDER", "domolibrary.auth.secrets_provider:get_secret"
    )

    with pytest.raises(
        RecursiveSecretsProviderError, match="DOMOLIBRARY_SECRETS_PROVIDER"
    ):
        get_secret("DOMO_ACCESS_TOKEN")


def provider_that_calls_get_secret(name: str) -> str | None:
    return get_secret(name)


def test_configured_provider_reentering_get_secret_raises_named_error(
    repo, monkeypatch
):
    monkeypatch.setenv(
        "DOMOLIBRARY_SECRETS_PROVIDER", f"{__name__}:provider_that_calls_get_secret"
    )

    with pytest.raises(RecursiveSecretsProviderError):
        get_secret("DOMO_ACCESS_TOKEN")


def provider_using_explicit_inner_provider(name: str) -> str | None:
    return get_secret(name, provider=fake_provider)


def test_configured_provider_may_call_get_secret_with_explicit_provider(
    repo, monkeypatch
):
    monkeypatch.setenv(
        "DOMOLIBRARY_SECRETS_PROVIDER",
        f"{__name__}:provider_using_explicit_inner_provider",
    )

    assert get_secret("DOMO_ACCESS_TOKEN") == "from-fake"


def test_recursive_provider_error_is_an_auth_error(repo, monkeypatch):
    monkeypatch.setenv(
        "DOMOLIBRARY_SECRETS_PROVIDER", "domolibrary.auth.secrets_provider:get_secret"
    )

    with pytest.raises(AuthError):
        get_secret("DOMO_ACCESS_TOKEN")
