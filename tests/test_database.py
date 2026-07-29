from pathlib import Path

from services.database import build_database


def test_database_persists_conversation(tmp_path: Path):
    database = build_database(f"sqlite:///{tmp_path / 'app.db'}")
    database.create_session("session-1")
    database.append_messages("session-1", [("user", "你好"), ("assistant", "你好，有什么可以帮你？")])

    assert database.session_exists("session-1")
    assert database.load_messages("session-1") == [
        ("user", "你好"),
        ("assistant", "你好，有什么可以帮你？"),
    ]

    assert database.delete_session("session-1") is True
    assert database.session_exists("session-1") is False

