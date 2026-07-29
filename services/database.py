"""结构化数据持久化层。

默认使用 SQLite；通过 DATABASE_URL 可切换到 SQLAlchemy 支持的数据库，
例如 ``mysql+pymysql://user:password@host/db``。
"""

import json
from datetime import datetime, timezone
from typing import Iterable, List, Optional, Tuple

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("conversation_sessions.id"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AnalyticsEvent(Base):
    __tablename__ = "analytics_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_name: Mapped[str] = mapped_column(String(128), index=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Database:
    """轻量数据库门面，隔离业务代码与具体数据库实现。"""

    def __init__(self, url: str):
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
        self.session_factory = sessionmaker(self.engine, expire_on_commit=False)

    def create_tables(self) -> None:
        Base.metadata.create_all(self.engine)

    def dispose(self) -> None:
        self.engine.dispose()

    def ping(self) -> bool:
        try:
            with self.engine.connect() as connection:
                connection.exec_driver_sql("SELECT 1")
            return True
        except Exception:
            return False

    def session_exists(self, session_id: str) -> bool:
        with self.session_factory() as db:
            return db.get(ConversationSession, session_id) is not None

    def create_session(self, session_id: str) -> None:
        with self.session_factory.begin() as db:
            db.add(ConversationSession(id=session_id))

    def touch_session(self, session_id: str) -> None:
        with self.session_factory.begin() as db:
            item = db.get(ConversationSession, session_id)
            if item:
                item.updated_at = utc_now()

    def load_messages(self, session_id: str) -> List[Tuple[str, str]]:
        with self.session_factory() as db:
            rows = db.scalars(
                select(ConversationMessage)
                .where(ConversationMessage.session_id == session_id)
                .order_by(ConversationMessage.id)
            ).all()
            return [(row.role, row.content) for row in rows]

    def append_messages(self, session_id: str, messages: Iterable[Tuple[str, str]]) -> None:
        with self.session_factory.begin() as db:
            db.add_all(
                ConversationMessage(session_id=session_id, role=role, content=content)
                for role, content in messages
            )
            item = db.get(ConversationSession, session_id)
            if item:
                item.updated_at = utc_now()

    def replace_messages(self, session_id: str, messages: Iterable[Tuple[str, str]]) -> None:
        with self.session_factory.begin() as db:
            rows = db.scalars(
                select(ConversationMessage).where(ConversationMessage.session_id == session_id)
            ).all()
            for row in rows:
                db.delete(row)
            db.add_all(
                ConversationMessage(session_id=session_id, role=role, content=content)
                for role, content in messages
            )
            item = db.get(ConversationSession, session_id)
            if item:
                item.updated_at = utc_now()

    def record_event(self, event_name: str, user_id: Optional[str], metadata: dict) -> int:
        with self.session_factory.begin() as db:
            event = AnalyticsEvent(
                event_name=event_name,
                user_id=user_id,
                metadata_json=json.dumps(metadata or {}, ensure_ascii=False),
            )
            db.add(event)
            db.flush()
            event_id = event.id
        return event_id

    def count_events(self, user_id: Optional[str] = None) -> int:
        with self.session_factory() as db:
            statement = select(AnalyticsEvent)
            if user_id is not None:
                statement = statement.where(AnalyticsEvent.user_id == user_id)
            return len(db.scalars(statement).all())

    def delete_session(self, session_id: str) -> bool:
        with self.session_factory.begin() as db:
            rows = db.scalars(
                select(ConversationMessage).where(ConversationMessage.session_id == session_id)
            ).all()
            existed = db.get(ConversationSession, session_id) is not None
            for row in rows:
                db.delete(row)
            item = db.get(ConversationSession, session_id)
            if item:
                db.delete(item)
            return existed


def build_database(url: str) -> Database:
    database = Database(url)
    database.create_tables()
    return database
