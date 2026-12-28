Live trail events for one board over Server-Sent Events. The session is rechecked while the stream stays open.
Entry: `api.py` router; `service.py` for the event reads the stream polls.
Depends on: `db`, `events`, `auth`, `boards`.
