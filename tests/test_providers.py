"""providers.load_dotenv 測試(修過的 .env 解析)。"""

import os

from midi_agent.providers import load_dotenv


def test_dotenv_strips_inline_comment(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('FOO_KEY=abc123   # 這是註解\n', encoding="utf-8")
    monkeypatch.delenv("FOO_KEY", raising=False)
    load_dotenv(str(env))
    assert os.environ["FOO_KEY"] == "abc123"  # 註解被去掉


def test_dotenv_empty_value_not_set(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("EMPTY_KEY=   # 只有註解沒有值\n", encoding="utf-8")
    monkeypatch.delenv("EMPTY_KEY", raising=False)
    load_dotenv(str(env))
    assert "EMPTY_KEY" not in os.environ  # 空值不設,免得誤蓋


def test_dotenv_existing_env_wins(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("SHELL_WINS=from_file\n", encoding="utf-8")
    monkeypatch.setenv("SHELL_WINS", "from_shell")
    load_dotenv(str(env))
    assert os.environ["SHELL_WINS"] == "from_shell"  # shell 既有值優先


def test_dotenv_strips_quotes(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('QUOTED="xyz"\n', encoding="utf-8")
    monkeypatch.delenv("QUOTED", raising=False)
    load_dotenv(str(env))
    assert os.environ["QUOTED"] == "xyz"


def test_dotenv_missing_file_is_noop(tmp_path):
    load_dotenv(str(tmp_path / "nope.env"))  # 不存在不應報錯
