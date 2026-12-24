"""Infisical secrets provider.

Seam: ``get_secret`` with the provider driven by a fake CLI runner. No live Infisical,
and no real secret value anywhere.
"""

import functools
import subprocess

import pytest

import domolibrary.auth.infisical as infisical_module
from domolibrary.auth.infisical import (
    InfisicalCliError,
    InfisicalCliNotFoundError,
    InfisicalNotLoggedInError,
    infisical_provider,
)
from domolibrary.auth.secrets_provider import SecretNotFoundError, get_secret
from domolibrary.base.exceptions import AuthError

FAKE_VALUE = "fake-value-not-real"


class FakeCli:
    """Records each call's argv and cwd, answers with a canned result."""

    def __init__(self, stdout="", stderr="", returncode=0, raises=None):
        self.result = subprocess.CompletedProcess([], returncode, stdout, stderr)
        self.raises = raises
        self.calls = []

    def __call__(self, argv, cwd):
        self.calls.append((list(argv), cwd))
        if self.raises:
            raise self.raises
        return self.result


@pytest.fixture
def repo(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    monkeypatch.chdir(tmp_path)
    for setting in (
        "DOMOLIBRARY_SECRETS_PROVIDER",
        "DOMOLIBRARY_INFISICAL_PATH",
        "DOMOLIBRARY_INFISICAL_ENV",
    ):
        monkeypatch.delenv(setting, raising=False)
    return tmp_path


def provider_over(cli):
    return functools.partial(infisical_provider, runner=cli)


def test_get_secret_reads_value_from_the_cli(repo):
    cli = FakeCli(stdout=FAKE_VALUE + "\n")

    assert get_secret("DOMO_TOKEN", provider=provider_over(cli)) == FAKE_VALUE


def test_cli_runs_from_repo_root_with_name_and_default_path(repo, monkeypatch):
    nested = repo / "projects" / "deep"
    nested.mkdir(parents=True)
    monkeypatch.chdir(nested)
    cli = FakeCli(stdout=FAKE_VALUE)

    get_secret("DOMO_TOKEN", provider=provider_over(cli))

    argv, cwd = cli.calls[0]
    assert argv[:3] == ["infisical", "secrets", "get"]
    assert "--plain" in argv and "--silent" in argv
    assert argv[argv.index("--path") + 1] == "/"
    assert argv[-2:] == ["--", "DOMO_TOKEN"]
    assert "--env" not in argv
    assert cwd == repo


def test_path_and_env_settings_are_passed_to_the_cli(repo, monkeypatch):
    monkeypatch.setenv("DOMOLIBRARY_INFISICAL_PATH", "/domo")
    (repo / ".env").write_text("DOMOLIBRARY_INFISICAL_ENV=prod\n")
    cli = FakeCli(stdout=FAKE_VALUE)

    get_secret("DOMO_TOKEN", provider=provider_over(cli))

    argv, _ = cli.calls[0]
    assert argv[argv.index("--path") + 1] == "/domo"
    assert argv[argv.index("--env") + 1] == "prod"


def test_configured_dotted_path_selects_infisical(repo, monkeypatch):
    monkeypatch.setenv(
        "DOMOLIBRARY_SECRETS_PROVIDER", "domolibrary.auth.infisical:infisical_provider"
    )
    cli = FakeCli(stdout=FAKE_VALUE)
    monkeypatch.setattr(infisical_module, "_run_cli", cli)

    assert get_secret("DOMO_TOKEN") == FAKE_VALUE
    assert len(cli.calls) == 1


def test_secret_the_cli_does_not_have_is_not_found(repo):
    # With --plain a missing secret prints nothing and exits 0.
    cli = FakeCli(stdout="")

    with pytest.raises(SecretNotFoundError) as excinfo:
        get_secret("DOMO_TOKEN", provider=provider_over(cli))

    missing_name = excinfo.value.secret_name
    assert missing_name == "DOMO_TOKEN"
    assert "infisical_provider" in excinfo.value.provider_name


def test_missing_folder_is_a_cli_error_not_a_missing_secret(repo):
    cli = FakeCli(returncode=1, stderr="Folder with path '/typo' not found")

    with pytest.raises(InfisicalCliError):
        get_secret("DOMO_TOKEN", provider=provider_over(cli))


def test_empty_value_is_missing_not_a_value(repo):
    cli = FakeCli(stdout="\n")

    assert infisical_provider("DOMO_TOKEN", runner=cli) is None
    with pytest.raises(SecretNotFoundError):
        get_secret("DOMO_TOKEN", provider=provider_over(cli))


def test_value_keeps_inner_and_leading_whitespace(repo):
    cli = FakeCli(stdout="  a b \n")

    assert infisical_provider("DOMO_TOKEN", runner=cli) == "  a b "


def test_whitespace_only_value_is_missing(repo):
    cli = FakeCli(stdout="   \n")

    assert infisical_provider("DOMO_TOKEN", runner=cli) is None


@pytest.mark.parametrize(
    "stderr",
    [
        "we couldn't find your logged in details, try running [infisical login]",
        "You are not logged in. Please run infisical login",
        "Error: unauthorized, token expired",
        "Please either run infisical init to connect to a project",
    ],
)
def test_not_logged_in_names_the_fix(repo, stderr):
    cli = FakeCli(returncode=1, stderr=stderr)

    with pytest.raises(InfisicalNotLoggedInError) as excinfo:
        get_secret("DOMO_TOKEN", provider=provider_over(cli))

    assert "infisical login" in str(excinfo.value)
    assert isinstance(excinfo.value, AuthError)


def test_missing_cli_names_the_fix(repo):
    cli = FakeCli(raises=FileNotFoundError("infisical"))

    with pytest.raises(InfisicalCliNotFoundError) as excinfo:
        get_secret("DOMO_TOKEN", provider=provider_over(cli))

    assert "infisical login" in str(excinfo.value)
    assert isinstance(excinfo.value, AuthError)
    assert isinstance(excinfo.value.__cause__, FileNotFoundError)


@pytest.mark.parametrize(
    "raised",
    [
        subprocess.TimeoutExpired(
            ["infisical"], 30, output=FAKE_VALUE, stderr=FAKE_VALUE
        ),
        PermissionError(FAKE_VALUE),
    ],
)
def test_timeout_and_permission_errors_are_named_and_leak_nothing(repo, raised):
    cli = FakeCli(raises=raised)

    with pytest.raises(InfisicalCliError) as excinfo:
        infisical_provider("DOMO_TOKEN", runner=cli)

    error = excinfo.value
    for cause in (error.__cause__, error.__context__):
        assert cause is None or FAKE_VALUE not in repr(vars(cause)) + str(cause)
    assert FAKE_VALUE not in str(error) + repr(error) + repr(error.args)
    assert FAKE_VALUE not in repr(vars(error))


def test_cli_stderr_is_not_echoed(repo):
    cli = FakeCli(returncode=2, stderr="secret-ish detail " + FAKE_VALUE)

    with pytest.raises(InfisicalCliError) as excinfo:
        infisical_provider("DOMO_TOKEN", runner=cli)

    assert FAKE_VALUE not in str(excinfo.value) + repr(vars(excinfo.value))
    assert "2" in str(excinfo.value)


def test_other_cli_failure_is_a_named_error_not_a_missing_secret(repo):
    cli = FakeCli(returncode=2, stderr="connection reset by peer")

    with pytest.raises(InfisicalCliError) as excinfo:
        get_secret("DOMO_TOKEN", provider=provider_over(cli))

    assert excinfo.value.returncode == 2


def test_failure_never_echoes_stdout(repo):
    cli = FakeCli(returncode=2, stdout=FAKE_VALUE, stderr="boom")

    with pytest.raises(InfisicalCliError) as excinfo:
        infisical_provider("DOMO_TOKEN", runner=cli)

    assert FAKE_VALUE not in str(excinfo.value)
    assert FAKE_VALUE not in repr(excinfo.value)


def test_provider_name_never_renders_the_runner(repo):
    cli = FakeCli(stdout="")

    with pytest.raises(SecretNotFoundError) as excinfo:
        get_secret("DOMO_TOKEN", provider=provider_over(cli))

    assert (
        excinfo.value.provider_name == "domolibrary.auth.infisical:infisical_provider"
    )


def test_get_secret_never_logs_the_value(repo, caplog):
    caplog.set_level("DEBUG")
    cli = FakeCli(stdout=FAKE_VALUE)

    get_secret("DOMO_TOKEN", provider=provider_over(cli))

    assert FAKE_VALUE not in caplog.text
