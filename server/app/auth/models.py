"""The signed-in person and the actor row that comments and claims point at."""

from typing import Literal

from app.wire import Api


class User(Api):
    id: str
    email: str
    name: str
    avatar_url: str | None


class Actor(Api):
    id: str
    name: str
    kind: Literal["human", "agent"]
    initials: str
    user_id: str | None
