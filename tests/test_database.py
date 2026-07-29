from pathlib import Path

from services.database import build_database
from api.dependencies import SessionManager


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
    database.dispose()


def test_session_manager_restores_history(tmp_path: Path):
    database = build_database(f"sqlite:///{tmp_path / 'sessions.db'}")
    manager = SessionManager(database)
    session_id, agent = manager.get_or_create()
    agent._finalize_response("first response")

    manager.clear(session_id)
    restored_id, restored = manager.get_or_create(session_id)
    assert restored_id == session_id
    assert restored.get_history()[0].content == "first response"
    database.dispose()
