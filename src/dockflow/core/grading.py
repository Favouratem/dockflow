"""What winning a shift means: a grade of 0 to 3 stars.

A shift is graded on two things the player controls: the on-time rate (pallets loaded on time
out of pallets unloaded) and how many trucks are still waiting in the yard when the shift ends.
The second rule stops a player from "winning" by leaving trucks outside: undocked trucks never
unload, so they could otherwise not lower the on-time rate.

Calibration (data/results/runs.csv and 6-seed checks): the automatic strategies reach 2-3 stars
on Easy and Normal; on Rush hour FIFO fails (80-86 %) and greedy + EDD mostly gets 1 star.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GradeRule:
    stars: int
    title: str
    min_on_time_pct: float
    max_trucks_waiting: int


GRADE_RULES = (
    GradeRule(3, "Excellent shift", 98.0, 0),
    GradeRule(2, "Good shift", 95.0, 5),
    GradeRule(1, "Shift passed", 90.0, 10),
)
FAILED = "Shift failed"


@dataclass(frozen=True)
class Grade:
    stars: int
    title: str

    @property
    def won(self) -> bool:
        """Victory: at least one star."""
        return self.stars > 0

    @property
    def star_text(self) -> str:
        return "*" * self.stars + "-" * (3 - self.stars)


def shift_grade(on_time_rate_pct: float, trucks_waiting: int) -> Grade:
    """The best grade whose two conditions are both met, else a failed shift."""
    for rule in GRADE_RULES:
        if on_time_rate_pct >= rule.min_on_time_pct and trucks_waiting <= rule.max_trucks_waiting:
            return Grade(rule.stars, rule.title)
    return Grade(0, FAILED)


def next_goal(grade: Grade) -> str | None:
    """What the next star needs, or None at three stars."""
    for rule, line in zip(GRADE_RULES, requirements(), strict=True):
        if rule.stars == grade.stars + 1:
            return line
    return None


def requirements() -> list[str]:
    """One line per grade, for the tutorial and the results screen."""
    lines = []
    for rule in GRADE_RULES:
        trucks = "no truck" if rule.max_trucks_waiting == 0 else f"<= {rule.max_trucks_waiting}"
        lines.append(
            f"{rule.stars} star{'s' if rule.stars > 1 else ''}: on time >= "
            f"{rule.min_on_time_pct:.0f} %, {trucks} waiting at 14:00"
        )
    return lines
