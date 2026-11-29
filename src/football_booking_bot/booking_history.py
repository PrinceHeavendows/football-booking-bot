"""Record user-confirmed SportyBet codes for deduplication until kickoff."""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import BetSlip, market_key


class DuplicateSelection(ValueError):
    """An exact match + market line already appears on a booked slip."""


class BookingHistory:
    """Persistent history for slips the user has booked manually."""

    def __init__(self, database_path: str | Path, *, read_only: bool = False) -> None:
        path = Path(database_path)
        self.read_only = read_only
        self._read_only_uri: str | None = None
        self._has_selection_table = True
        self._has_legacy_table = False
        if read_only:
            if not path.is_file():
                self.database_path: str | None = None
                self._has_selection_table = False
                self._has_legacy_table = False
                return
            self.database_path = str(path)
            self._read_only_uri = f"{path.resolve().as_uri()}?mode=ro"
            with sqlite3.connect(self._read_only_uri, uri=True) as connection:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
                self._has_selection_table = "booked_selections" in tables
                self._has_legacy_table = "booked_markets" in tables
            return

        if path.parent != Path(""):
            path.parent.mkdir(parents=True, exist_ok=True)
        self.database_path = str(path)
        with sqlite3.connect(self.database_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS booked_selections (
                    event_id TEXT NOT NULL,
                    market_id TEXT NOT NULL,
                    specifier TEXT NOT NULL,
                    kickoff_at TEXT NOT NULL,
                    booking_code TEXT NOT NULL,
                    PRIMARY KEY (event_id, market_id, specifier)
                )
                """
            )
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            self._has_legacy_table = "booked_markets" in tables

    @staticmethod
    def _keys(slip: BetSlip) -> list[tuple[str, str, str, str]]:
        keys: list[tuple[str, str, str, str]] = []
        seen: set[tuple[str, str, str]] = set()
        for leg in slip.legs:
            kickoff = leg.fixture.starts_at
            if kickoff.tzinfo is None or kickoff.utcoffset() is None:
                raise ValueError("Fixture kickoff times must include a timezone.")
            key = market_key(
                leg.fixture.id, leg.market.id, leg.market.specifier
            )
            if key in seen:
                raise DuplicateSelection(
                    f"Slip repeats match + market line: {key[0]} / {key[1]} / {key[2]}"
                )
            seen.add(key)
            kickoff_utc = kickoff.astimezone(timezone.utc).isoformat(
                timespec="microseconds"
            )
            keys.append((key[0], key[1], key[2], kickoff_utc))
        return keys

    def is_used(
        self, event_id: str, market_id: str, specifier: str | None = None
    ) -> bool:
        """Check deduplication state, expiring records at kickoff."""
        if self.database_path is None:
            return False
        now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        if self.read_only:
            assert self._read_only_uri is not None
            connection_context = sqlite3.connect(self._read_only_uri, uri=True)
        else:
            connection_context = sqlite3.connect(self.database_path)
        with connection_context as connection:
            if self._has_selection_table:
                row = connection.execute(
                    """
                    SELECT 1 FROM booked_selections
                    WHERE event_id = ? AND market_id = ? AND specifier = ?
                        AND kickoff_at > ?
                    """,
                    (event_id, market_id, specifier or "", now),
                ).fetchone()
                if row is not None:
                    return True
            # Older releases did not store line specifiers, so their records
            # conservatively block every line for that match + market.
            if self._has_legacy_table:
                row = connection.execute(
                    """
                    SELECT 1 FROM booked_markets
                    WHERE event_id = ? AND market_id = ? AND kickoff_at > ?
                    """,
                    (event_id, market_id, now),
                ).fetchone()
                return row is not None
        return False

    def record_manual_booking(self, slip: BetSlip, booking_code: str) -> None:
        """Save a code after the user confirms manual booking on SportyBet."""
        if self.read_only:
            raise RuntimeError("Booking history is read-only.")
        if not booking_code.strip():
            raise ValueError("A SportyBet booking code is required.")
        keys = self._keys(slip)
        if any(
            self.is_used(event_id, market_id, specifier or None)
            for event_id, market_id, specifier, _kickoff in keys
        ):
            raise DuplicateSelection(
                "At least one match + market line was already recorded before kickoff."
            )
        now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        try:
            with sqlite3.connect(self.database_path) as connection:
                connection.execute("DELETE FROM booked_selections WHERE kickoff_at <= ?", (now,))
                if self._has_legacy_table:
                    connection.execute(
                        "DELETE FROM booked_markets WHERE kickoff_at <= ?", (now,)
                    )
                connection.executemany(
                    """
                    INSERT INTO booked_selections
                        (event_id, market_id, specifier, kickoff_at, booking_code)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [(*key, booking_code.strip()) for key in keys],
                )
        except sqlite3.IntegrityError as error:
            raise DuplicateSelection(
                "At least one match + market line was already recorded before kickoff."
            ) from error
