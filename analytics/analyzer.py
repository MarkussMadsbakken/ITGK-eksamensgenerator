from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from models import ConfigStats, ExamProgressionInfo, GenerationStats
from plots.metric_plots import MetricPlotsMixin
from plots.generation_plots import GenerationPlotsMixin
from plots.progression_plots import ProgressionPlotsMixin
from plots.theme_plots import ThemePlotsMixin


class ExamDataAnalyzer(MetricPlotsMixin, ThemePlotsMixin, ProgressionPlotsMixin, GenerationPlotsMixin):
    def __init__(self, results_dir: Path) -> None:
        self.results_dir = results_dir
        self.all_results: list[dict[str, Any]] = []
        self.config_stats: dict[str, ConfigStats] = {}
        self.generation_stats: dict[str, GenerationStats] = {}
        self.df: pd.DataFrame = pd.DataFrame()

        sns.set_style("whitegrid")
        plt.rcParams['figure.facecolor'] = 'white'

    def load_data(self) -> None:
        if not self.results_dir.exists():
            raise FileNotFoundError(f"Results directory not found: {self.results_dir}")

        files = sorted(self.results_dir.glob("*.json"))
        if not files:
            raise FileNotFoundError(f"No JSON files found in {self.results_dir}")

        for file_path in files:
            with file_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    self.all_results.extend(data)

    def get_config_key(self, result: dict[str, Any]) -> str:
        config = result.get("configuration", {})
        chain_type = config.get("chainType", "unknown")
        kb = config.get("knowledgeBase", "unknown")
        model = config.get("model", "unknown")
        return f"{chain_type}|{kb}|{model}"

    def parse_config_key(self, key: str) -> tuple[str, str, str]:
        parts = key.split("|")
        if len(parts) == 3:
            return tuple(parts)  # type: ignore[return-value]
        return ("unknown", "unknown", "unknown")

    def get_chain_display_name(self, chain_type: str) -> str:
        chain_mapping = {
            "naive": "Naiv",
            "single-agent": "Enkelagent",
            "multi-agent": "Fleragent",
            "unknown": "Ukjent",
        }
        return chain_mapping.get(chain_type, chain_type)

    def get_model_colors(self) -> dict[str, str]:
        return {
            "openai": "#1f77b4",
            "mistralai": "#ff7f0e",
            "moonshotai": "#2ca02c",
            "unknown": "#7f7f7f",
        }

    def get_model_display_name(self, model: str) -> str:
        model_mapping = {
            "openai": "OpenAI/gpt-oss-120b",
            "mistralai": "Mistralai/Mistral-Large-3-675B-Instruct-2512-NVFP4",
            "moonshotai": "MoonshotAI/Kimi-K2.6",
            "unknown": "Unknown",
        }
        return model_mapping.get(model, model)

    def get_short_model_name(self, model: str) -> str:
        model_mapping = {
            "openai": "OpenAI/gpt-oss-120b",
            "mistralai": "Mistralai/Large-3",
            "moonshotai": "MoonshotAI/Kimi-K2.6",
            "unknown": "Unknown",
        }
        return model_mapping.get(model, model)

    def get_legend_model_name(self, model: str) -> str:
        model_mapping = {
            "openai": "gpt-oss-120b",
            "mistralai": "Mistral-3",
            "moonshotai": "Kimi-K2.6",
            "unknown": "Unknown",
        }
        return model_mapping.get(model, model)

    def get_abbrev_model_name(self, model: str) -> str:
        model_mapping = {
            "openai": "GPT",
            "mistralai": "Mis.",
            "moonshotai": "Kimi",
            "unknown": "?",
        }
        return model_mapping.get(model, model)

    def analyze_data(self) -> None:
        # Accumulate per-exam progression data across all result files.
        # Key: (config_key, exam_name) — a single exam's data can be split across
        # multiple JSON files (e.g. static-analysis vs function-progression-analysis).
        exam_acc: dict[tuple[str, str], dict] = {}

        for result in self.all_results:
            config_key = self.get_config_key(result)
            if config_key not in self.config_stats:
                chain_type, kb, model = self.parse_config_key(config_key)
                self.config_stats[config_key] = ConfigStats(
                    chain_type=chain_type,
                    knowledge_base=kb,
                    model=model,
                )

            stats = self.config_stats[config_key]
            exam_name = result.get("examName", "unknown")

            acc_key = (config_key, exam_name)
            if acc_key not in exam_acc:
                exam_acc[acc_key] = {
                    "total_tasks": None,
                    "progression_by_task": {},
                    "total_events": 0,
                    "tasks_with_progression": set(),
                    "missed_by_task": {},
                    "total_missed": 0,
                }
            acc = exam_acc[acc_key]

            for dp in result.get("dataPoints", []):
                if not isinstance(dp, dict):
                    continue

                dp_type = dp.get("type")

                if dp_type == "noDisallowedConstructs":
                    stats.no_disallowed_constructs.total += 1
                    has_violations = dp.get("hasDisallowedConstructs", False)
                    if has_violations:
                        stats.no_disallowed_constructs.failed += 1
                        for construct in dp.get("disallowedConstructs", []):
                            name = construct.get("constructName", "unknown")
                            stats.disallowed_constructs[name] = stats.disallowed_constructs.get(name, 0) + 1
                    else:
                        stats.no_disallowed_constructs.passed += 1

                elif dp_type == "functionProgression":
                    stats.function_progression.total += 1
                    progressions = dp.get("progression", [])
                    stats.progression_events.extend(progressions)

                    for prog in progressions:
                        task_num = prog.get("taskNumber", 0)
                        if task_num > 0:
                            calls = prog.get("callsToEarlierFunctions", [])
                            # Count distinct earlier functions called (breadth).
                            # Supports both old format (list of strings) and new format (list of dicts).
                            # callCount is intentionally ignored: a function called twice in a
                            # solution is still one reuse event, not two.
                            distinct_count = len(calls) if isinstance(calls, list) else 0

                            stats.progression_by_task[task_num] = stats.progression_by_task.get(task_num, 0) + distinct_count
                            acc["progression_by_task"][task_num] = acc["progression_by_task"].get(task_num, 0) + distinct_count
                            acc["total_events"] += distinct_count
                            acc["tasks_with_progression"].add(task_num)

                    if dp.get("hasProgression", False):
                        stats.function_progression.passed += 1
                    else:
                        stats.function_progression.failed += 1

                elif dp_type == "functionParameterCount":
                    stats.function_parameter_count.total += 1
                    stats.all_param_counts.extend(dp.get("allParamCounts", []))
                    for v in dp.get("violations", []):
                        stats.param_violations.append({
                            "functionName": v.get("functionName", "unknown"),
                            "paramCount": v.get("paramCount", 0),
                            "taskNumber": v.get("taskNumber", 0),
                        })
                    if dp.get("passed", False):
                        stats.function_parameter_count.passed += 1
                    else:
                        stats.function_parameter_count.failed += 1

                elif dp_type == "astParseFailure":
                    stats.ast_parse_failures += 1

                elif dp_type == "themeAnalysis":
                    theme = dp.get("theme", "unknown")
                    stats.themes[theme] = stats.themes.get(theme, 0) + 1
                    keywords = dp.get("themeKeywords", [])
                    if isinstance(keywords, list):
                        if theme not in stats.theme_keywords:
                            stats.theme_keywords[theme] = {}
                        for keyword in keywords:
                            stats.theme_keywords[theme][keyword] = stats.theme_keywords[theme].get(keyword, 0) + 1

                elif dp_type == "difficultyRanking":
                    stats.difficulty_total += 1
                    follows = dp.get("followsExpectedProgression", {})
                    swaps = follows.get("swapsNeeded", 0)
                    stats.difficulty_total_swaps += swaps
                    stats.difficulty_swap_distribution[swaps] = (
                        stats.difficulty_swap_distribution.get(swaps, 0) + 1
                    )
                    if follows.get("followsProgression"):
                        stats.difficulty_follows_progression += 1

                elif dp_type == "referenceSolutionValidity":
                    stats.solution_validity.total += 1
                    times_failed = dp.get("timesFailed", 0)
                    stats.solution_attempt_distribution[times_failed] = (
                        stats.solution_attempt_distribution.get(times_failed, 0) + 1
                    )
                    if dp.get("isValid", False):
                        stats.solution_validity.passed += 1
                    else:
                        stats.solution_validity.failed += 1

                elif dp_type == "potentialFunctionProgression":
                    stats.potential_progression.total += 1
                    task_num = dp.get("currentTaskNumber", 0)
                    if dp.get("hasPotentialProgression", False):
                        stats.potential_progression.passed += 1
                        if task_num > 0:
                            stats.potential_missed_by_task[task_num] = (
                                stats.potential_missed_by_task.get(task_num, 0) + 1
                            )
                            potential_list = dp.get("potentialProgression", [])
                            missed_distinct = sum(
                                len(entry.get("callsToEarlierFunctions", []))
                                for entry in potential_list
                                if isinstance(entry, dict)
                            )
                            if missed_distinct > 0:
                                acc["missed_by_task"][task_num] = (
                                    acc["missed_by_task"].get(task_num, 0) + missed_distinct
                                )
                                acc["total_missed"] += missed_distinct
                    else:
                        stats.potential_progression.failed += 1

                elif dp_type == "numberOfTasks":
                    acc["total_tasks"] = dp.get("numTasks", 0)

                elif dp_type == "generationInfo":
                    chain_type, kb, model = self.parse_config_key(config_key)
                    if config_key not in self.generation_stats:
                        self.generation_stats[config_key] = GenerationStats(
                            chain_type=chain_type, knowledge_base=kb, model=model
                        )
                    gs = self.generation_stats[config_key]
                    gs.prompt_tokens.append(dp.get("promptTokens", 0))
                    gs.completion_tokens.append(dp.get("completionTokens", 0))
                    gs.generation_times_ms.append(dp.get("generationTimeMs", 0))
                    gs.exams_generated.append(dp.get("examsGenerated", 1))
                    rounds = dp.get("critiqueRounds", 0)
                    if rounds > 0:
                        gs.critique_rounds.append(rounds)
                        gs.critique_passes.append(dp.get("critiquePasses", 0))

        # Create ExamProgressionInfo after all results are processed so that
        # progression data (from function-progression files) and task counts
        # (from static-analysis files) are combined for each exam.
        for (config_key, exam_name), acc in exam_acc.items():
            if acc["total_tasks"] is not None:
                stats = self.config_stats[config_key]
                exam_info = ExamProgressionInfo(
                    exam_name=exam_name,
                    total_tasks=acc["total_tasks"],
                    total_progression_events=acc["total_events"],
                    progression_events_by_task=acc["progression_by_task"],
                    tasks_with_progression=len(acc["tasks_with_progression"]),
                    total_missed_events=acc["total_missed"],
                    missed_events_by_task=acc["missed_by_task"],
                )
                stats.exam_progression_info.append(exam_info)

    def create_dataframe(self) -> pd.DataFrame:
        rows = []
        for config_key, stats in self.config_stats.items():
            rows.append({
                "config_key": config_key,
                "chain_type": stats.chain_type,
                "knowledge_base": stats.knowledge_base,
                "model": stats.model,
                "disallowed_total": stats.no_disallowed_constructs.total,
                "disallowed_passed": stats.no_disallowed_constructs.passed,
                "disallowed_failed": stats.no_disallowed_constructs.failed,
                "disallowed_rate": stats.no_disallowed_constructs.pass_rate,
                "progression_total": stats.function_progression.total,
                "progression_passed": stats.function_progression.passed,
                "progression_failed": stats.function_progression.failed,
                "progression_rate": stats.function_progression.pass_rate,
                "potential_progression_total": stats.potential_progression.total,
                "potential_progression_passed": stats.potential_progression.passed,
                "potential_progression_rate": stats.potential_progression.pass_rate,
                "parameter_total": stats.function_parameter_count.total,
                "parameter_passed": stats.function_parameter_count.passed,
                "parameter_failed": stats.function_parameter_count.failed,
                "parameter_rate": stats.function_parameter_count.pass_rate,
                "ast_failures": stats.ast_parse_failures,
                "difficulty_follows": stats.difficulty_follows_progression,
                "difficulty_swaps": stats.difficulty_total_swaps,
                "solution_total": stats.solution_validity.total,
                "solution_passed": stats.solution_validity.passed,
                "solution_failed": stats.solution_validity.failed,
                "solution_rate": stats.solution_validity.pass_rate,
                "unique_themes": len(stats.themes),
            })

        self.df = pd.DataFrame(rows)
        return self.df

    def print_summary(self) -> None:
        print("=" * 80)
        print("EXAM DATA ANALYSIS SUMMARY")
        print("=" * 80)
        print(f"\nTotal Results: {len(self.all_results):,}")
        print(f"Total Configurations: {len(self.config_stats)}")

        print("\n" + "-" * 80)
        print("CONFIGURATION DETAILS")
        print("-" * 80)

        for config_key, stats in self.config_stats.items():
            chain_type, kb, model = self.parse_config_key(config_key)
            print(f"\n{config_key}:")
            print(f"  Chain Type: {chain_type}")
            print(f"  Knowledge Base: {kb}")
            print(f"  Model: {self.get_model_display_name(model)}")
            print(f"  No Disallowed Constructs: {stats.no_disallowed_constructs.pass_rate:.1f}% pass rate")
            print(f"  Function Progression: {stats.function_progression.pass_rate:.1f}% pass rate")
            print(f"  Parameter Count: {stats.function_parameter_count.pass_rate:.1f}% pass rate")
            print(f"  Solution Validity: {stats.solution_validity.pass_rate:.1f}% pass rate")
            print(f"  Themes: {len(stats.themes)} unique themes")

    def run(self, output_dir: Path) -> None:
        self.load_data()
        self.analyze_data()
        self.create_dataframe()

        print("\n" + "=" * 80)
        self.print_summary()

        print("\n" + "-" * 80)
        print("GENERATING PLOTS")
        print("-" * 80)

        self.plot_progression_analysis(output_dir)
        self.plot_themes_analysis(output_dir)
        self.plot_task_count(output_dir)
        self.plot_difficulty_analysis(output_dir)
        self.plot_solution_validity_analysis(output_dir)
        self.plot_parameter_count_analysis(output_dir)
        self.plot_disallowed_constructs_analysis(output_dir)
        self.plot_progression_variance(output_dir)
        self.plot_combined_progression_with_variance(output_dir)
        self.plot_missed_opportunity_heatmap(output_dir)
        self.plot_progression_comparison(output_dir)
        self.plot_generation_cost(output_dir)
        self.plot_critique_analysis(output_dir)

        print("=" * 80)
