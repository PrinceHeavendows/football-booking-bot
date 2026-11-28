"""Interfaces between the core pipeline and external integrations."""

from typing import Protocol, Sequence

from .models import Fixture, SelectionRef


class FixtureProvider(Protocol):
    def upcoming_fixtures(self) -> Sequence[Fixture]: ...


class Strategy(Protocol):
    def generate_candidates(
        self, fixtures: Sequence[Fixture]
    ) -> Sequence[Sequence[SelectionRef]]: ...
