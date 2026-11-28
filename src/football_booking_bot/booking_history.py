"""Record user-confirmed SportyBet codes for deduplication until kickoff."""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import BetSlip


class DuplicateSelection(ValueError):
    """A match + market already appears on a previously booked slip."""


class BookingHistory:
    """Persistent history for slips the user has booked manually."""

    def __init__(self, database_path: str | Path) -> None:
        path = Path(database_path)
        if path.parent != Path(""):
            path.parent.mkdir(parents=True, exist_ok=True)
        self.database_path = str(path)
        with sqlite3.connect(self.database_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS booked_markets (
                    event_id TEXT NOT NULL,
                    market_id TEXT NOT NULL,
                    kickoff_at TEXT NOT NULL,
                    booking_code TEXT NOT NULL,
                    PRIMARY KEY (event_id, market_id)
                )
                """
            )

    @staticmethod
    def _keys(slip: BetSlip) -> list[tuple[str, str, str]]:
        keys: list[tuple[str, str, str]] = []
        seen: set[tuple[str, str]] = set()
        for leg in slip.legs:
            kickoff = leg.fixture.starts_at
            if kickoff.tzinfo is None or kickoff.utcoffset() is None:
                raise ValueError("Fixture kickoff times must include a timezone.")
            key = (leg.fixture.id, leg.market.id)
            if key in seen:
                raise DuplicateSelection(
                    f"Slip repeats match + market: {key[0]} / {key[1]}"
                )
            seen.add(key)
            kickoff_utc = kickoff.astimezone(timezone.utc).isoformat(
                timespec="microseconds"
            )
            keys.append((key[0], key[1], kickoff_utc))
        return keys

    def is_used(self, event_id: str, market_id: str) -> bool:
        """Check deduplication state, expiring records at kickoff."""
        now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        with sqlite3.connect(self.database_path) as connection:
            connection.execute(
                "DELETE FROM booked_markets WHERE kickoff_at <= ?", (now,)
            )
            row = connection.execute(
                """
                SELECT 1 FROM booked_markets
                WHERE event_id = ? AND market_id = ?
                """,
                (event_id, market_id),
            ).fetchone()
        return row is not None

    def record_manual_booking(self, slip: BetSlip, booking_code: str) -> None:
        """Save a code after the user confirms manual booking on SportyBet."""
        if not booking_code.strip():
            raise ValueError("A SportyBet booking code is required.")
        keys = self._keys(slip)
        now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        try:
            with sqlite3.connect(self.database_path) as connection:
                connection.execute(
                    "DELETE FROM booked_markets WHERE kickoff_at <= ?", (now,)
                )
                connection.executemany(
                    """
                    INSERT INTO booked_markets
                        (event_id, market_id, kickoff_at, booking_code)
                    VALUES (?, ?, ?, ?)
                    """,
                    [(*key, booking_code.strip()) for key in keys],
                )
        except sqlite3.IntegrityError as error:
            raise DuplicateSelection(
                "At least one match + market was already recorded before kickoff."
            ) from error
