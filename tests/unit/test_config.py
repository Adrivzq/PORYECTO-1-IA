import importlib
import os

from src import config


def test_load_dotenv_reads_values_without_overriding_the_environment(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nNEW_SETTING=hello\nEXISTING=from_file\nQUOTED=\"two words\"\n", encoding="utf-8")
    monkeypatch.setenv("EXISTING", "from_environment")
    monkeypatch.delenv("NEW_SETTING", raising=False)
    monkeypatch.delenv("QUOTED", raising=False)
    config.load_dotenv(env_file)
    assert os.environ["NEW_SETTING"] == "hello"
    assert os.environ["EXISTING"] == "from_environment"
    assert os.environ["QUOTED"] == "two words"
    monkeypatch.delenv("NEW_SETTING")
    monkeypatch.delenv("QUOTED")


def test_missing_env_file_is_ignored(tmp_path):
    config.load_dotenv(tmp_path / "absent.env")


def test_osrm_url_can_be_overridden_and_always_ends_with_a_slash(monkeypatch):
    from src import roads
    monkeypatch.setenv("OSRM_URL", "http://localhost:5000/route/v1/driving")
    reloaded = importlib.reload(roads)
    assert reloaded.OSRM_URL == "http://localhost:5000/route/v1/driving/"
    monkeypatch.delenv("OSRM_URL")
    importlib.reload(roads)
