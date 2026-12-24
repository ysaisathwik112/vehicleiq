import pytest

from vehicleiq.config import load_settings
from vehicleiq.errors import ConfigError


def test_defaults():
    s = load_settings(env={})
    assert s.max_upload_mb == 8 and s.detector_model is None


def test_env_and_secrets_precedence():
    s = load_settings(env={"VEHICLEIQ_MAX_UPLOAD_MB": "4"}, secrets={"max_upload_mb": 6, "detector_conf": "0.5"})
    assert s.max_upload_mb == 6 and s.detector_conf == 0.5 and s.max_upload_bytes == 6 * 1024 * 1024


def test_blank_values_ignored():
    assert load_settings(env={"VEHICLEIQ_DETECTOR_MODEL": "  "}).detector_model is None


@pytest.mark.parametrize("env", [{"VEHICLEIQ_MAX_UPLOAD_MB": "abc"}, {"VEHICLEIQ_MAX_UPLOAD_MB": "0"}, {"VEHICLEIQ_DETECTOR_CONF": "1.5"}, {"VEHICLEIQ_HISTORY_LIMIT": "0"}])
def test_invalid_settings_raise(env):
    with pytest.raises(ConfigError):
        load_settings(env=env)
