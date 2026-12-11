from dataclasses import dataclass


@dataclass(frozen=True)
class View:
    durations_ms: tuple
    total_ms: int

    @classmethod
    def capture(cls, durations):
        fixed = tuple(durations)
        return cls(fixed, sum(fixed))
