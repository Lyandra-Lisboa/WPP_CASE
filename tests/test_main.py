import pytest
from src.main import _validate_env, _validate_inputs


def test_validate_env_raises_when_vars_missing(monkeypatch):
    monkeypatch.delenv("CLIENT_ID", raising=False)
    monkeypatch.delenv("CLIENT_SECRET", raising=False)
    monkeypatch.delenv("JWT_KEY", raising=False)
    with pytest.raises(OSError, match="CLIENT_ID"):
        _validate_env()


def test_validate_env_passes_when_vars_set(monkeypatch):
    monkeypatch.setenv("CLIENT_ID", "c_id")
    monkeypatch.setenv("CLIENT_SECRET", "c_sec")
    monkeypatch.setenv("JWT_KEY", "j_key")
    _validate_env()  # should not raise


def test_validate_inputs_raises_when_planejado_missing(tmp_path):
    with pytest.raises(FileNotFoundError, match="Planejado"):
        _validate_inputs(str(tmp_path / "missing_plan.csv"))


def test_validate_inputs_passes_when_planejado_exists(tmp_path):
    planejado = tmp_path / "planejado.csv"
    planejado.write_text("data")
    _validate_inputs(str(planejado))  # should not raise
