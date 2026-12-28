"""Loads the demo boards from seed_data.py into the database.

    uv run python seed.py --email you@gmail.com --name "Your Name"

Use the email of the Google account you will sign in with: the boards then belong to you.
Prints the two demo API keys (shown once, like in the app). Safe to run twice: it skips if the data exists.
"""

import argparse
from datetime import UTC, datetime, timedelta

from app.auth.service import upsert_user
from app.config import load_settings
from app.db import Database, Tx
from app.keys import service as keys
from app.keys.models import ApiKey
from app.plans.section_ids import all_section_ids, assign_section_ids
from seed_data import (
    B1,
    BOARDS,
    CARDS,
    COMMENTS,
    DEMO_KEYS,
    DEPENDENCIES,
    EVENTS,
    MODULES,
    PLAN_VERSIONS,
    STACK,
)


def ago(hours: float) -> str:
    """An ISO timestamp `hours` in the past, in the same format as db.now()."""
    moment = datetime.now(UTC) - timedelta(hours=hours)
    return moment.isoformat(timespec="microseconds").replace("+00:00", "Z")


def seed(tx: Tx, email: str, name: str) -> list[tuple[ApiKey, str]]:
    """Insert everything. Returns the demo keys with their raw values."""
    actor = _seed_people(tx, email, name)
    _seed_boards(tx, actor["you_user_id"])
    _seed_modules(tx)
    _seed_cards(tx)
    _seed_comments(tx, actor)
    _seed_events(tx, actor)
    seed_plans(tx, actor)
    return seed_keys(tx, actor)


def _seed_people(tx: Tx, email: str, name: str) -> dict[str, str]:
    user = upsert_user(tx, email, name, None)
    human_actor = tx.one("SELECT id FROM actors WHERE user_id = :user_id", user_id=user.id)
    assert human_actor is not None
    for actor_id, actor_name, initials in (("cursor", "Cursor – dev", "Cu"), ("claude", "Claude Code – design", "CC")):
        tx.run(
            "INSERT INTO actors (id, name, kind, initials) VALUES (:id, :name, 'agent', :initials)",
            id=actor_id,
            name=actor_name,
            initials=initials,
        )
    return {"you": human_actor["id"], "cursor": "cursor", "claude": "claude", "you_user_id": user.id}


def _seed_boards(tx: Tx, owner_id: str) -> None:
    for board_id, board_name, prefix, background, next_number, hours in BOARDS:
        tx.run(
            """INSERT INTO boards (id, name, key_prefix, background, theme_id, owner_id, next_card_number, created_at)
               VALUES (:id, :name, :prefix, :background, 'paper-mint', :owner, :next, :at)""",
            id=board_id, name=board_name, prefix=prefix, background=background, owner=owner_id, next=next_number, at=ago(hours),
        )  # fmt: skip
        for label, color in (("design", "purple"), ("dev", "blue")):
            tx.run(
                "INSERT INTO labels (id, board_id, name, color) VALUES (:id, :board_id, :name, :color)",
                id=f"{board_id}-{label}", board_id=board_id, name=label, color=color,
            )  # fmt: skip


def _seed_modules(tx: Tx) -> None:
    for module_id, board_id, module_name, color, order in MODULES:
        tx.run(
            "INSERT INTO modules (id, board_id, name, color, ord) VALUES (:id, :board_id, :name, :color, :order)",
            id=module_id, board_id=board_id, name=module_name, color=color, order=order,
        )  # fmt: skip


def _seed_cards(tx: Tx) -> None:
    for card_row in CARDS:
        _insert_card(tx, card_row)
    tx.run(
        "INSERT INTO card_links (id, card_id, label, url) VALUES ('l1', 'c1', 'Timeline spec', 'https://example.com/trail-timeline-spec')"
    )
    for card_id, depends_on in DEPENDENCIES:
        tx.run(
            "INSERT INTO card_dependencies (card_id, depends_on_card_id) VALUES (:card_id, :depends_on)",
            card_id=card_id, depends_on=depends_on,
        )


def _insert_card(tx: Tx, card_row: tuple[object, ...]) -> None:
    (
        card_id, key, board_id, lane, title, description, module_id, labels, acceptance,
        ticked, claimed_by, claimed_ago, branch, position, card_hours,
    ) = card_row
    assert isinstance(card_id, str)
    assert isinstance(key, str)
    assert isinstance(board_id, str)
    assert isinstance(lane, str)
    assert isinstance(title, str)
    assert isinstance(description, str)
    assert isinstance(module_id, str)
    assert isinstance(labels, list)
    assert isinstance(acceptance, list)
    assert isinstance(ticked, int)
    assert claimed_by is None or isinstance(claimed_by, str)
    assert claimed_ago is None or isinstance(claimed_ago, int | float)
    assert branch is None or isinstance(branch, str)
    assert isinstance(position, int | float)
    assert isinstance(card_hours, int | float)
    tx.run(
        """INSERT INTO cards (id, board_id, key, status, title, description, module_id, claimed_by, claimed_at,
                              branch, position, created_at)
           VALUES (:id, :board_id, :key, :status, :title, :description, :module, :claimed_by, :claimed_at, :branch, :position, :at)""",
        id=card_id, board_id=board_id, key=key, status=lane, title=title, description=description, module=module_id,
        claimed_by=claimed_by, claimed_at=ago(claimed_ago) if claimed_ago else None, branch=branch,
        position=position, at=ago(card_hours),
    )  # fmt: skip
    for label in labels:
        assert isinstance(label, str)
        tx.run(
            "INSERT INTO card_labels (card_id, label_id) VALUES (:card_id, :label_id)",
            card_id=card_id, label_id=f"{board_id}-{label}",
        )
    for order, text in enumerate(acceptance):
        assert isinstance(text, str)
        tx.run(
            "INSERT INTO acceptance_items (id, card_id, text, ord, done) VALUES (:id, :card_id, :text, :order, :done)",
            id=f"{card_id}-{order + 1}", card_id=card_id, text=text, order=order, done=int(order < ticked),
        )  # fmt: skip


def _seed_comments(tx: Tx, actor: dict[str, str]) -> None:
    for comment_id, card_id, who, body, comment_hours, kind, comment_reason, resolved_ago, resolved_by in COMMENTS:
        tx.run(
            """INSERT INTO comments (id, card_id, actor_id, body, kind, reason, resolved_at, resolved_by, created_at)
               VALUES (:id, :card_id, :actor_id, :body, :kind, :reason, :resolved_at, :resolved_by, :at)""",
            id=comment_id, card_id=card_id, actor_id=actor[who], body=body, kind=kind, reason=comment_reason,
            resolved_at=ago(resolved_ago) if resolved_ago else None,
            resolved_by=actor[resolved_by] if resolved_by else None,
            at=ago(comment_hours),
        )  # fmt: skip


def _seed_events(tx: Tx, actor: dict[str, str]) -> None:
    for (
        event_id, event_type, event_hours, summary, event_card, who, event_reason, detail, event_comment, version,
    ) in EVENTS:
        tx.run(
            """INSERT INTO events (id, board_id, card_id, comment_id, actor_id, type, at, summary, reason, detail, version)
               VALUES (:id, :board_id, :card, :comment, :actor_id, :type, :at, :summary, :reason, :detail, :version)""",
            id=event_id, board_id=B1, card=event_card, comment=event_comment, actor_id=actor[who], type=event_type,
            at=ago(event_hours), summary=summary, reason=event_reason, detail=detail, version=version,
        )  # fmt: skip


def seed_plans(tx: Tx, actor: dict[str, str]) -> None:
    """Plan v1 to v3 of the first board. Each heading gets a section id; the same title keeps its id."""
    saved: list[str] = []
    for version, author, hint, hours, stack, markdown in PLAN_VERSIONS:
        with_ids = assign_section_ids(markdown, saved[-1] if saved else "", avoid=all_section_ids(saved))
        saved.append(with_ids)
        tx.run(
            """INSERT INTO plan_versions (board_id, version, author_id, hint, markdown, created_at)
               VALUES (:board_id, :version, :author_id, :hint, :markdown, :at)""",
            board_id=B1, version=version, author_id=actor[author], hint=hint, markdown=with_ids, at=ago(hours),
        )  # fmt: skip
        for position, name in enumerate(stack):
            tech, category, catalog_id, why = STACK[name]
            tx.run(
                """INSERT INTO plan_version_technologies (board_id, version, position, name, category, catalog_id, why)
                   VALUES (:board_id, :version, :position, :name, :category, :catalog_id, :why)""",
                board_id=B1, version=version, position=position, name=tech, category=category,
                catalog_id=catalog_id, why=why,
            )  # fmt: skip


def seed_keys(tx: Tx, actor: dict[str, str]) -> list[tuple[ApiKey, str]]:
    """The two demo keys, acting as the demo agents. Returns each key with its raw value."""
    made = []
    for key_name, actor_id, label, used_ago, hours in DEMO_KEYS:
        raw, key_id = keys.new_raw_key(), f"k-{actor_id}"
        tx.run(
            """INSERT INTO api_keys (id, board_id, actor_id, name, key_hash, last4, all_labels, last_used_at, created_at)
               VALUES (:id, :board_id, :actor_id, :name, :hash, :last4, 0, :used, :at)""",
            id=key_id, board_id=B1, actor_id=actor_id, name=key_name, hash=keys.hash_key(raw), last4=raw[-4:],
            used=ago(used_ago), at=ago(hours),
        )  # fmt: skip
        tx.run(
            "INSERT INTO api_key_labels (api_key_id, label_id) VALUES (:key_id, :label_id)",
            key_id=key_id, label_id=f"{B1}-{label}",
        )
        made.append((keys.get_key(tx, key_id), raw))
    # The first key has read SL-3 up to comment m3 and has seen plan v2, so it has news waiting.
    tx.run("INSERT INTO read_cursors (api_key_id, card_id, last_comment_id) VALUES ('k-cursor', 'c3', 'm3')")
    keys.mark_plan_seen(tx, "k-cursor", 2)
    return made


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the Snooplog demo data.")
    parser.add_argument("--email", default="raza@example.com", help="the Google account that will own the boards")
    parser.add_argument("--name", default="Raza")
    args = parser.parse_args()

    db = Database(load_settings())
    with db.transaction() as tx:
        if tx.one("SELECT 1 AS present FROM boards WHERE id = :id", id=B1):
            print("Demo data is already loaded. Nothing to do.")
            return
        made = seed(tx, args.email, args.name)
    print(f"Loaded 3 boards, 16 cards and plan v1-v3 for {args.email}. Demo API keys (shown once):")
    for key, raw in made:
        print(f"  {key.name}: {raw}")


if __name__ == "__main__":
    main()
