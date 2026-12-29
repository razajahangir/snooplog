"""SQL for users, actors, and sessions."""

from app.db import Row, Tx


def actor_for_user(tx: Tx, user_id: str) -> Row | None:
    return tx.one("SELECT * FROM actors WHERE user_id = :user_id", user_id=user_id)


def user_for_session(tx: Tx, session_id: str, now: str) -> Row | None:
    return tx.one(
        """SELECT users.* FROM sessions
           JOIN users ON users.id = sessions.user_id
           WHERE sessions.id = :session_id AND sessions.expires_at > :now""",
        session_id=session_id,
        now=now,
    )


def user_id_for_email(tx: Tx, email: str) -> Row | None:
    return tx.one("SELECT id FROM users WHERE email = :email", email=email)


def insert_user(tx: Tx, user_id: str, email: str, name: str, avatar_url: str | None) -> None:
    tx.defer(
        "INSERT INTO users (id, email, name, avatar_url) VALUES (:id, :email, :name, :avatar_url)",
        id=user_id,
        email=email,
        name=name,
        avatar_url=avatar_url,
    )


def insert_human_actor(tx: Tx, actor_id: str, name: str, initials: str, user_id: str) -> None:
    tx.defer(
        """INSERT INTO actors (id, name, kind, initials, user_id)
           VALUES (:id, :name, 'human', :initials, :user_id)""",
        id=actor_id,
        name=name,
        initials=initials,
        user_id=user_id,
    )


def update_user_profile(tx: Tx, user_id: str, name: str, avatar_url: str | None) -> None:
    tx.defer(
        "UPDATE users SET name = :name, avatar_url = :avatar_url WHERE id = :id",
        name=name,
        avatar_url=avatar_url,
        id=user_id,
    )


def insert_session(tx: Tx, session_id: str, user_id: str, created_at: str, expires_at: str) -> None:
    tx.defer(
        """INSERT INTO sessions (id, user_id, created_at, expires_at)
           VALUES (:id, :user_id, :created_at, :expires_at)""",
        id=session_id,
        user_id=user_id,
        created_at=created_at,
        expires_at=expires_at,
    )


def delete_sessions_for_user(tx: Tx, user_id: str) -> None:
    tx.defer("DELETE FROM sessions WHERE user_id = :user_id", user_id=user_id)
