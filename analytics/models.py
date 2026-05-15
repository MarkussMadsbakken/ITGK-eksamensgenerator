from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class MetricStats:
    total: int = 0
    passed: int = 0
    failed: int = 0

    @property
    def pass_rate(self) -> float:
        if self.total == 0:
            return 0.0
        return (self.passed / self.total) * 100


@dataclass
class ExamProgressionInfo:
    exam_name: str
    total_tasks: int
    total_progression_events: int
    progression_events_by_task: dict[int, int]
    tasks_with_progression: int
    total_missed_events: int = 0
    missed_events_by_task: dict[int, int] = field(default_factory=dict)


@dataclass
class GenerationStats:
    chain_type: str
    knowledge_base: str
    model: str

    prompt_tokens: list[int] = field(default_factory=list)
    completion_tokens: list[int] = field(default_factory=list)
    generation_times_ms: list[int] = field(default_factory=list)
    exams_generated: list[int] = field(default_factory=list)

    # Multi-agent only: number of critique rounds per generation
    critique_rounds: list[int] = field(default_factory=list)
    # Multi-agent only: how many of those critiques passed per generation
    critique_passes: list[int] = field(default_factory=list)


@dataclass
class ConfigStats:
    chain_type: str
    knowledge_base: str
    model: str

    no_disallowed_constructs: MetricStats = field(default_factory=MetricStats)
    function_progression: MetricStats = field(default_factory=MetricStats)
    potential_progression: MetricStats = field(default_factory=MetricStats)
    function_parameter_count: MetricStats = field(default_factory=MetricStats)
    solution_validity: MetricStats = field(default_factory=MetricStats)
    solution_attempt_distribution: dict[int, int] = field(default_factory=dict)

    all_param_counts: list[int] = field(default_factory=list)
    param_violations: list[dict[str, Any]] = field(default_factory=list)

    themes: dict[str, int] = field(default_factory=dict)
    theme_keywords: dict[str, dict[str, int]] = field(default_factory=dict)
    disallowed_constructs: dict[str, int] = field(default_factory=dict)

    progression_events: list[Any] = field(default_factory=list)
    progression_by_task: dict[int, int] = field(default_factory=dict)
    progression_binary_by_task: dict[int, int] = field(default_factory=dict)
    potential_missed_by_task: dict[int, int] = field(default_factory=dict)

    exam_progression_info: list[ExamProgressionInfo] = field(default_factory=list)

    ast_parse_failures: int = 0
    difficulty_total: int = 0
    difficulty_follows_progression: int = 0
    difficulty_total_swaps: int = 0
    difficulty_swap_distribution: dict[int, int] = field(default_factory=dict)
