from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt


def get_default_results_dir() -> Path:
	return Path(__file__).resolve().parents[2] / "analysis-results"


def load_analysis_results(results_dir: Path) -> list[dict[str, Any]]:
	if not results_dir.exists():
		raise FileNotFoundError(f"Analysis results folder not found: {results_dir}")

	results: list[dict[str, Any]] = []
	files = sorted(results_dir.glob("*.json"))

	if not files:
		raise FileNotFoundError(f"No analysis result files found in {results_dir}")

	for file_path in files:
		with file_path.open("r", encoding="utf-8") as handle:
			payload = json.load(handle)

		if not isinstance(payload, list):
			raise ValueError(
				f"Expected a JSON array in {file_path.name}, got {type(payload).__name__}"
			)

		for index, item in enumerate(payload):
			if not isinstance(item, dict):
				raise ValueError(
					f"Expected each analysis result to be an object in {file_path.name}, "
					f"but item {index} is {type(item).__name__}"
				)
			results.append(item)

	return results


def configuration_key(result: dict[str, Any]) -> str:
	configuration = result.get("configuration", {})
	chain_type = configuration.get("chainType", "unknown")
	knowledge_base = configuration.get("knowledgeBase", "unknown")
	model = configuration.get("model", "unknown")
	return f"{chain_type} | {knowledge_base} | {model}"


def model_key(result: dict[str, Any]) -> str:
	configuration = result.get("configuration", {})
	return configuration.get("model", "unknown")


def chain_type_key(result: dict[str, Any]) -> str:
	configuration = result.get("configuration", {})
	return configuration.get("chainType", "unknown")


def knowledge_base_key(result: dict[str, Any]) -> str:
	configuration = result.get("configuration", {})
	return configuration.get("knowledgeBase", "unknown")


def analysis_type_key(result: dict[str, Any]) -> str:
	data_points = result.get("dataPoints", [])
	if not data_points:
		return "unknown"
	data_point = data_points[0]
	return data_point.get("type", "unknown") if isinstance(data_point, dict) else "unknown"


def exam_theme_key(result: dict[str, Any]) -> str:
	data_points = result.get("dataPoints", [])
	for data_point in data_points:
		if isinstance(data_point, dict) and data_point.get("type") == "themeAnalysis":
			return data_point.get("theme", "unknown")
	return "unknown"


def create_metric_bucket() -> dict[str, int | dict[str, int]]:
	return {
		"dataPoints": 0,
		"withViolations": 0,
		"withoutViolations": 0,
		"constructCounts": {},
	}


def create_progression_bucket() -> dict[str, int]:
	return {
		"dataPoints": 0,
		"withProgression": 0,
		"withoutProgression": 0,
		"totalProgressionCalls": 0,
	}


def create_parameter_bucket() -> dict[str, int | float]:
	return {
		"dataPoints": 0,
		"passed": 0,
		"failed": 0,
		"totalViolations": 0,
		"sumAverageParamCounts": 0.0,
	}


def create_ast_parse_failure_bucket() -> dict[str, int]:
	return {
		"dataPoints": 0,
		"totalFailures": 0,
	}


def create_theme_analysis_bucket() -> dict[str, Any]:
	return {
		"dataPoints": 0,
		"themes": {},
		"keywords": {},
	}


def create_difficulty_ranking_bucket() -> dict[str, int]:
	return {
		"dataPoints": 0,
		"followsProgression": 0,
		"doesNotFollowProgression": 0,
		"totalSwapsNeeded": 0,
	}


def create_solution_validity_bucket() -> dict[str, Any]:
	return {
		"dataPoints": 0,
		"validSolutions": 0,
		"invalidSolutions": 0,
		"totalVerifications": 0,
		"totalFailures": 0,
		"modelValidityCounts": {},
	}


def create_summary_template(total_runs: int, group_by_configuration: bool = True) -> dict[str, Any]:
	template = {
		"totalAnalysisRuns": total_runs,
		"overall": {
			"noDisallowedConstructs": create_metric_bucket(),
			"functionProgression": create_progression_bucket(),
			"functionParameterCount": create_parameter_bucket(),
			"astParseFailure": create_ast_parse_failure_bucket(),
			"themeAnalysis": create_theme_analysis_bucket(),
			"difficultyRanking": create_difficulty_ranking_bucket(),
			"referenceSolutionValidity": create_solution_validity_bucket(),
		},
	}

	if group_by_configuration:
		template["configurations"] = {}
	else:
		template["groups"] = {}

	return template


def create_config_summary(analysis_runs: int) -> dict[str, Any]:
	return {
		"analysisRuns": analysis_runs,
		"exams": [],
		"noDisallowedConstructs": create_metric_bucket(),
		"functionProgression": create_progression_bucket(),
		"functionParameterCount": create_parameter_bucket(),
		"astParseFailure": create_ast_parse_failure_bucket(),
		"themeAnalysis": create_theme_analysis_bucket(),
		"difficultyRanking": create_difficulty_ranking_bucket(),
		"referenceSolutionValidity": create_solution_validity_bucket(),
	}


def create_exam_summary(result: dict[str, Any]) -> dict[str, Any]:
	return {
		"examName": result.get("examName", "unknown"),
		"configName": result.get("configName", "unknown"),
		"dataPointCount": len(result.get("dataPoints", []))
		if isinstance(result.get("dataPoints", []), list)
		else 0,
		"disallowedConstructViolations": 0,
		"functionProgressionCalls": 0,
		"functionParameterViolations": 0,
		"difficultySwapsNeeded": 0,
		"difficultyFollowsProgression": False,
		"solutionValidityChecks": 0,
		"validSolutionCount": 0,
	}


def increment_bucket(bucket: dict[str, Any], key: str, amount: int = 1) -> None:
	bucket[key] += amount


def add_construct_counts(
	constructs: list[dict[str, Any]],
	config_counts: Counter[str],
	overall_counts: Counter[str],
	exam_summary: dict[str, Any],
) -> None:
	for construct in constructs:
		if not isinstance(construct, dict):
			continue
		construct_name = construct.get("constructName", "unknown")
		config_counts[construct_name] += 1
		overall_counts[construct_name] += 1
		exam_summary["disallowedConstructViolations"] += 1


def process_no_disallowed_constructs(
	data_point: dict[str, Any],
	config_summary: dict[str, Any],
	overall_summary: dict[str, Any],
	config_counts: Counter[str],
	overall_counts: Counter[str],
	exam_summary: dict[str, Any],
) -> None:
	constructs = data_point.get("disallowedConstructs", [])
	if not isinstance(constructs, list):
		constructs = []

	increment_bucket(config_summary["noDisallowedConstructs"], "dataPoints")
	increment_bucket(overall_summary["noDisallowedConstructs"], "dataPoints")

	if bool(data_point.get("hasDisallowedConstructs")):
		increment_bucket(config_summary["noDisallowedConstructs"], "withViolations")
		increment_bucket(overall_summary["noDisallowedConstructs"], "withViolations")
	else:
		increment_bucket(config_summary["noDisallowedConstructs"], "withoutViolations")
		increment_bucket(overall_summary["noDisallowedConstructs"], "withoutViolations")

	add_construct_counts(constructs, config_counts, overall_counts, exam_summary)


def process_function_progression(
	data_point: dict[str, Any],
	config_summary: dict[str, Any],
	overall_summary: dict[str, Any],
	exam_summary: dict[str, Any],
) -> None:
	progression = data_point.get("progression", [])
	if not isinstance(progression, list):
		progression = []

	increment_bucket(config_summary["functionProgression"], "dataPoints")
	increment_bucket(overall_summary["functionProgression"], "dataPoints")
	increment_bucket(
		config_summary["functionProgression"],
		"withProgression" if bool(data_point.get("hasProgression")) else "withoutProgression",
	)
	increment_bucket(
		overall_summary["functionProgression"],
		"withProgression" if bool(data_point.get("hasProgression")) else "withoutProgression",
	)
	increment_bucket(config_summary["functionProgression"], "totalProgressionCalls", len(progression))
	increment_bucket(overall_summary["functionProgression"], "totalProgressionCalls", len(progression))
	exam_summary["functionProgressionCalls"] += len(progression)


def process_function_parameter_count(
	data_point: dict[str, Any],
	config_summary: dict[str, Any],
	overall_summary: dict[str, Any],
	exam_summary: dict[str, Any],
) -> None:
	violations = data_point.get("violations", [])
	if not isinstance(violations, list):
		violations = []

	increment_bucket(config_summary["functionParameterCount"], "dataPoints")
	increment_bucket(overall_summary["functionParameterCount"], "dataPoints")
	increment_bucket(
		config_summary["functionParameterCount"],
		"passed" if bool(data_point.get("passed")) else "failed",
	)
	increment_bucket(
		overall_summary["functionParameterCount"],
		"passed" if bool(data_point.get("passed")) else "failed",
	)
	increment_bucket(config_summary["functionParameterCount"], "totalViolations", len(violations))
	increment_bucket(overall_summary["functionParameterCount"], "totalViolations", len(violations))

	avg_param_count = data_point.get("averageParamCount", 0)
	if isinstance(avg_param_count, (int, float)) and avg_param_count > 0:
		config_summary["functionParameterCount"]["sumAverageParamCounts"] += avg_param_count
		overall_summary["functionParameterCount"]["sumAverageParamCounts"] += avg_param_count

	exam_summary["functionParameterViolations"] += len(violations)


def process_ast_parse_failure(
	config_summary: dict[str, Any],
	overall_summary: dict[str, Any],
) -> None:
	increment_bucket(config_summary["astParseFailure"], "dataPoints")
	increment_bucket(overall_summary["astParseFailure"], "dataPoints")
	increment_bucket(config_summary["astParseFailure"], "totalFailures")
	increment_bucket(overall_summary["astParseFailure"], "totalFailures")


def process_theme_analysis(
	data_point: dict[str, Any],
	config_summary: dict[str, Any],
	overall_summary: dict[str, Any],
) -> None:
	increment_bucket(config_summary["themeAnalysis"], "dataPoints")
	increment_bucket(overall_summary["themeAnalysis"], "dataPoints")

	theme = data_point.get("theme", "unknown")
	keywords = data_point.get("themeKeywords", [])
	unique_keywords = sorted({keyword for keyword in keywords if isinstance(keyword, str) and keyword})

	if theme not in config_summary["themeAnalysis"]["themes"]:
		config_summary["themeAnalysis"]["themes"][theme] = {"count": 0, "keywords": set()}
	config_summary["themeAnalysis"]["themes"][theme]["count"] += 1
	config_summary["themeAnalysis"]["themes"][theme]["keywords"].update(unique_keywords)

	if theme not in overall_summary["themeAnalysis"]["themes"]:
		overall_summary["themeAnalysis"]["themes"][theme] = {"count": 0, "keywords": set()}
	overall_summary["themeAnalysis"]["themes"][theme]["count"] += 1
	overall_summary["themeAnalysis"]["themes"][theme]["keywords"].update(unique_keywords)

	for keyword in unique_keywords:
		config_summary["themeAnalysis"]["keywords"][keyword] = config_summary["themeAnalysis"]["keywords"].get(keyword, 0) + 1
		overall_summary["themeAnalysis"]["keywords"][keyword] = overall_summary["themeAnalysis"]["keywords"].get(keyword, 0) + 1


def process_difficulty_ranking(
	config_summary: dict[str, Any],
	overall_summary: dict[str, Any],
	exam_summary: dict[str, Any],
	data_point: dict[str, Any],
) -> None:
	increment_bucket(config_summary["difficultyRanking"], "dataPoints")
	increment_bucket(overall_summary["difficultyRanking"], "dataPoints")

	follows_expected = data_point.get("followsExpectedProgression", {})
	follows_progression = bool(follows_expected.get("followsProgression"))
	swaps_needed = follows_expected.get("swapsNeeded", 0)

	if follows_progression:
		increment_bucket(config_summary["difficultyRanking"], "followsProgression")
		increment_bucket(overall_summary["difficultyRanking"], "followsProgression")
	else:
		increment_bucket(config_summary["difficultyRanking"], "doesNotFollowProgression")
		increment_bucket(overall_summary["difficultyRanking"], "doesNotFollowProgression")

	if isinstance(swaps_needed, int):
		increment_bucket(config_summary["difficultyRanking"], "totalSwapsNeeded", swaps_needed)
		increment_bucket(overall_summary["difficultyRanking"], "totalSwapsNeeded", swaps_needed)
		exam_summary["difficultySwapsNeeded"] = swaps_needed
		exam_summary["difficultyFollowsProgression"] = follows_progression


def process_reference_solution_validity(
	data_point: dict[str, Any],
	config_summary: dict[str, Any],
	overall_summary: dict[str, Any],
	exam_summary: dict[str, Any],
) -> None:
	increment_bucket(config_summary["referenceSolutionValidity"], "dataPoints")
	increment_bucket(overall_summary["referenceSolutionValidity"], "dataPoints")

	is_valid = bool(data_point.get("isValid"))
	times_verified = data_point.get("timesVerified", 0)
	times_failed = data_point.get("timesFailed", 0)
	analysis_model = data_point.get("analysisModel", "unknown")
	issues = data_point.get("issues", [])

	if is_valid:
		increment_bucket(config_summary["referenceSolutionValidity"], "validSolutions")
		increment_bucket(overall_summary["referenceSolutionValidity"], "validSolutions")
	else:
		increment_bucket(config_summary["referenceSolutionValidity"], "invalidSolutions")
		increment_bucket(overall_summary["referenceSolutionValidity"], "invalidSolutions")

	if isinstance(times_verified, int):
		increment_bucket(
			config_summary["referenceSolutionValidity"], "totalVerifications", times_verified
		)
		increment_bucket(
			overall_summary["referenceSolutionValidity"], "totalVerifications", times_verified
		)

	if isinstance(times_failed, int):
		increment_bucket(config_summary["referenceSolutionValidity"], "totalFailures", times_failed)
		increment_bucket(overall_summary["referenceSolutionValidity"], "totalFailures", times_failed)

	# Track validity by model
	if analysis_model not in config_summary["referenceSolutionValidity"]["modelValidityCounts"]:
		config_summary["referenceSolutionValidity"]["modelValidityCounts"][analysis_model] = {
			"valid": 0,
			"invalid": 0,
		}
	if analysis_model not in overall_summary["referenceSolutionValidity"]["modelValidityCounts"]:
		overall_summary["referenceSolutionValidity"]["modelValidityCounts"][analysis_model] = {
			"valid": 0,
			"invalid": 0,
		}

	if is_valid:
		config_summary["referenceSolutionValidity"]["modelValidityCounts"][analysis_model]["valid"] += 1
		overall_summary["referenceSolutionValidity"]["modelValidityCounts"][analysis_model]["valid"] += 1
	else:
		config_summary["referenceSolutionValidity"]["modelValidityCounts"][analysis_model][
			"invalid"
		] += 1
		overall_summary["referenceSolutionValidity"]["modelValidityCounts"][analysis_model][
			"invalid"
		] += 1

	exam_summary["solutionValidityChecks"] += 1
	if is_valid:
		exam_summary["validSolutionCount"] += 1


def process_data_point(
	data_point: dict[str, Any],
	config_summary: dict[str, Any],
	overall_summary: dict[str, Any],
	config_counts: Counter[str],
	overall_counts: Counter[str],
	exam_summary: dict[str, Any],
) -> None:
	data_type = data_point.get("type")
	if data_type == "noDisallowedConstructs":
		process_no_disallowed_constructs(
			data_point,
			config_summary,
			overall_summary,
			config_counts,
			overall_counts,
			exam_summary,
		)
		return

	if data_type == "functionProgression":
		process_function_progression(data_point, config_summary, overall_summary, exam_summary)
		return

	if data_type == "functionParameterCount":
		process_function_parameter_count(data_point, config_summary, overall_summary, exam_summary)
		return

	if data_type == "astParseFailure":
		process_ast_parse_failure(config_summary, overall_summary)
		return

	if data_type == "themeAnalysis":
		process_theme_analysis(data_point, config_summary, overall_summary)
		return

	if data_type == "difficultyRanking":
		process_difficulty_ranking(config_summary, overall_summary, exam_summary, data_point)
		return

	if data_type == "referenceSolutionValidity":
		process_reference_solution_validity(
			data_point, config_summary, overall_summary, exam_summary
		)


def finalize_counts(bucket: dict[str, Any], counts: Counter[str]) -> None:
	bucket["constructCounts"] = dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def finalize_themes(bucket: dict[str, Any]) -> None:
	themes = bucket.get("themes", {})
	for theme_name, theme_data in themes.items():
		if isinstance(theme_data.get("keywords"), set):
			theme_data["keywords"] = sorted(theme_data["keywords"])


def finalize_keyword_counts(bucket: dict[str, Any]) -> None:
	keywords = bucket.get("keywords", {})
	bucket["keywords"] = dict(sorted(keywords.items(), key=lambda item: (-item[1], item[0])))


def summarize_results(results: list[dict[str, Any]], group_by: str = "configuration") -> dict[str, Any]:
	if group_by == "configuration":
		return sumarize_by_configuration(results)
	elif group_by == "model":
		return summarize_by_key(results, model_key, "model")
	elif group_by == "chainType":
		return summarize_by_key(results, chain_type_key, "chainType")
	elif group_by == "knowledgeBase":
		return summarize_by_key(results, knowledge_base_key, "knowledgeBase")
	elif group_by == "theme":
		return summarize_by_key(results, exam_theme_key, "theme")
	else:
		return sumarize_by_configuration(results)


def sumarize_by_configuration(results: list[dict[str, Any]]) -> dict[str, Any]:
	summary = create_summary_template(len(results), group_by_configuration=True)
	grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
	for result in results:
		grouped[configuration_key(result)].append(result)

	overall_construct_counts: Counter[str] = Counter()

	for config_name, config_results in grouped.items():
		config_summary = create_config_summary(len(config_results))
		config_construct_counts: Counter[str] = Counter()

		for result in config_results:
			data_points = result.get("dataPoints", [])
			if not isinstance(data_points, list):
				raise ValueError(
					f"Expected dataPoints to be a list for exam {result.get('examName', 'unknown')}"
				)

			exam_summary = create_exam_summary(result)
			for data_point in data_points:
				if isinstance(data_point, dict):
					process_data_point(
						data_point,
						config_summary,
						summary["overall"],
						config_construct_counts,
						overall_construct_counts,
						exam_summary,
					)

			config_summary["exams"].append(exam_summary)

		finalize_counts(config_summary["noDisallowedConstructs"], config_construct_counts)
		finalize_themes(config_summary["themeAnalysis"])
		finalize_keyword_counts(config_summary["themeAnalysis"])
		summary["configurations"][config_name] = config_summary

	finalize_counts(summary["overall"]["noDisallowedConstructs"], overall_construct_counts)
	finalize_themes(summary["overall"]["themeAnalysis"])
	finalize_keyword_counts(summary["overall"]["themeAnalysis"])
	return summary


def summarize_by_key(
	results: list[dict[str, Any]], key_function, group_name: str
) -> dict[str, Any]:
	summary = create_summary_template(len(results), group_by_configuration=False)
	grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
	for result in results:
		grouped[key_function(result)].append(result)

	overall_construct_counts: Counter[str] = Counter()

	for group_key, group_results in grouped.items():
		group_summary = create_config_summary(len(group_results))
		group_construct_counts: Counter[str] = Counter()

		for result in group_results:
			data_points = result.get("dataPoints", [])
			if not isinstance(data_points, list):
				raise ValueError(
					f"Expected dataPoints to be a list for exam {result.get('examName', 'unknown')}"
				)

			exam_summary = create_exam_summary(result)
			for data_point in data_points:
				if isinstance(data_point, dict):
					process_data_point(
						data_point,
						group_summary,
						summary["overall"],
						group_construct_counts,
						overall_construct_counts,
						exam_summary,
					)

			group_summary["exams"].append(exam_summary)

		finalize_counts(group_summary["noDisallowedConstructs"], group_construct_counts)
		finalize_themes(group_summary["themeAnalysis"])
		finalize_keyword_counts(group_summary["themeAnalysis"])
		summary["groups"][group_key] = group_summary

	finalize_counts(summary["overall"]["noDisallowedConstructs"], overall_construct_counts)
	finalize_themes(summary["overall"]["themeAnalysis"])
	finalize_keyword_counts(summary["overall"]["themeAnalysis"])
	return summary


def format_summary(summary: dict[str, Any]) -> str:
	return json.dumps(summary, indent=2, ensure_ascii=False)


def create_config_constructs_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	configs_or_groups = summary.get("configurations", summary.get("groups", {}))
	config_names = list(configs_or_groups.keys())
	num_configs = len(config_names)
	if num_configs == 0:
		return None

	cols = min(2, num_configs)
	rows = (num_configs + cols - 1) // cols
	fig, axes_array = plt.subplots(rows, cols, figsize=(16, 5 * rows))

	# Flatten axes for consistent indexing
	if rows == 1 and cols == 1:
		axes_list = [axes_array]
	elif rows == 1 or cols == 1:
		axes_list = list(axes_array)
	else:
		axes_list = list(axes_array.flat)

	for idx, config_name in enumerate(config_names):
		ax = axes_list[idx]

		construct_counts = configs_or_groups[config_name]["noDisallowedConstructs"]["constructCounts"]
		top_for_config = list(construct_counts.items())[:10]

		if top_for_config:
			construct_names, construct_values = zip(*top_for_config)
			ax.barh(list(reversed(construct_names)), list(reversed(construct_values)), color="#F58518")
			ax.set_title(f"Top constructs: {config_name}", fontweight="bold", fontsize=10)
			ax.set_xlabel("Count")
			ax.grid(axis="x", alpha=0.2)
		else:
			ax.text(0.5, 0.5, "No disallowed constructs", ha="center", va="center")
			ax.set_title(f"Top constructs: {config_name}", fontweight="bold", fontsize=10)

	for idx in range(num_configs, len(axes_list)):
		fig.delaxes(axes_list[idx])

	plt.tight_layout()
	constructs_path = output_dir / "disallowed-constructs-by-config.png"
	fig.savefig(constructs_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return constructs_path


def create_themes_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	all_themes = summary["overall"]["themeAnalysis"]["themes"]
	if not all_themes:
		return None

	theme_names = []
	theme_counts = []
	for theme_name, theme_data in sorted(all_themes.items(), key=lambda x: -x[1]["count"])[:12]:
		theme_names.append(theme_name)
		theme_counts.append(theme_data["count"])

	fig, ax = plt.subplots(figsize=(12, 6))
	ax.barh(list(reversed(theme_names)), list(reversed(theme_counts)), color="#54A24B")
	ax.set_title("Top themes across all exams", fontweight="bold")
	ax.set_xlabel("Count")
	ax.grid(axis="x", alpha=0.2)
	plt.tight_layout()

	themes_path = output_dir / "themes-overview.png"
	fig.savefig(themes_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return themes_path


def create_theme_keywords_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	all_keywords = summary["overall"]["themeAnalysis"]["keywords"]
	if not all_keywords:
		return None

	keyword_items = sorted(all_keywords.items(), key=lambda item: (-item[1], item[0]))[:12]
	keyword_names = [item[0] for item in keyword_items]
	keyword_counts = [item[1] for item in keyword_items]

	fig, ax = plt.subplots(figsize=(12, 6))
	ax.barh(list(reversed(keyword_names)), list(reversed(keyword_counts)), color="#00A3A3")
	ax.set_title("Top theme keywords across all exams", fontweight="bold")
	ax.set_xlabel("Count")
	ax.grid(axis="x", alpha=0.2)
	plt.tight_layout()

	keywords_path = output_dir / "theme-keywords-overview.png"
	fig.savefig(keywords_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return keywords_path


def create_theme_keywords_by_config_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	configs_or_groups = summary.get("configurations", summary.get("groups", {}))
	config_names = list(configs_or_groups.keys())
	num_configs = len(config_names)
	if num_configs == 0:
		return None

	cols = min(2, num_configs)
	rows = (num_configs + cols - 1) // cols
	fig, axes_array = plt.subplots(rows, cols, figsize=(16, 5 * rows))

	# Flatten axes for consistent indexing
	if rows == 1 and cols == 1:
		axes_list = [axes_array]
	elif rows == 1 or cols == 1:
		axes_list = list(axes_array)
	else:
		axes_list = list(axes_array.flat)

	for idx, config_name in enumerate(config_names):
		ax = axes_list[idx]
		keywords = configs_or_groups[config_name]["themeAnalysis"]["keywords"]
		top_keywords = sorted(keywords.items(), key=lambda item: (-item[1], item[0]))[:10]

		if top_keywords:
			keyword_names = [item[0] for item in top_keywords]
			keyword_counts = [item[1] for item in top_keywords]
			ax.barh(list(reversed(keyword_names)), list(reversed(keyword_counts)), color="#00A3A3")
			ax.set_title(f"Top keywords: {config_name}", fontweight="bold", fontsize=10)
			ax.set_xlabel("Count")
			ax.grid(axis="x", alpha=0.2)
		else:
			ax.text(0.5, 0.5, "No theme keywords", ha="center", va="center")
			ax.set_title(f"Top keywords: {config_name}", fontweight="bold", fontsize=10)

	for idx in range(num_configs, len(axes_list)):
		fig.delaxes(axes_list[idx])

	plt.tight_layout()
	keywords_by_config_path = output_dir / "theme-keywords-by-config.png"
	fig.savefig(keywords_by_config_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return keywords_by_config_path


def create_themes_by_config_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	configs_or_groups = summary.get("configurations", summary.get("groups", {}))
	config_names = list(configs_or_groups.keys())
	num_configs = len(config_names)
	if num_configs == 0:
		return None

	cols = min(2, num_configs)
	rows = (num_configs + cols - 1) // cols
	fig, axes_array = plt.subplots(rows, cols, figsize=(16, 5 * rows))

	# Flatten axes for consistent indexing
	if rows == 1 and cols == 1:
		axes_list = [axes_array]
	elif rows == 1 or cols == 1:
		axes_list = list(axes_array)
	else:
		axes_list = list(axes_array.flat)

	for idx, config_name in enumerate(config_names):
		ax = axes_list[idx]
		themes = configs_or_groups[config_name]["themeAnalysis"]["themes"]
		# themes is dict[str, {count: int, keywords: list}]
		top_themes = sorted(
			themes.items(), key=lambda item: -item[1].get("count", 0)
		)[:10]

		if top_themes:
			theme_names = [t[0] for t in top_themes]
			theme_counts = [t[1].get("count", 0) for t in top_themes]
			ax.barh(list(reversed(theme_names)), list(reversed(theme_counts)), color="#6A5DAD")
			ax.set_title(f"Top themes: {config_name}", fontweight="bold", fontsize=10)
			ax.set_xlabel("Count")
			ax.grid(axis="x", alpha=0.2)
		else:
			ax.text(0.5, 0.5, "No themes", ha="center", va="center")
			ax.set_title(f"Top themes: {config_name}", fontweight="bold", fontsize=10)

	for idx in range(num_configs, len(axes_list)):
		fig.delaxes(axes_list[idx])

	plt.tight_layout()
	themes_by_config_path = output_dir / "themes-by-config.png"
	fig.savefig(themes_by_config_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return themes_by_config_path


def create_top_items_grid(
	panel_items: dict[str, Counter[str]],
	output_path: Path,
	title_prefix: str,
	empty_text: str,
	color: str,
) -> Path | None:
	if not panel_items:
		return None

	panel_names = sorted(panel_items.keys())
	num_panels = len(panel_names)
	cols = min(2, num_panels)
	rows = (num_panels + cols - 1) // cols
	fig, axes_array = plt.subplots(rows, cols, figsize=(16, 5 * rows))

	if rows == 1 and cols == 1:
		axes_list = [axes_array]
	elif rows == 1 or cols == 1:
		axes_list = list(axes_array)
	else:
		axes_list = list(axes_array.flat)

	for idx, panel_name in enumerate(panel_names):
		ax = axes_list[idx]
		counter = panel_items[panel_name]
		top_items = counter.most_common(10)
		if top_items:
			item_names, item_counts = zip(*top_items)
			ax.barh(list(reversed(item_names)), list(reversed(item_counts)), color=color)
			ax.set_xlabel("Count")
			ax.grid(axis="x", alpha=0.2)
		else:
			ax.text(0.5, 0.5, empty_text, ha="center", va="center")
		ax.set_title(f"{title_prefix}: {panel_name}", fontweight="bold", fontsize=10)

	for idx in range(num_panels, len(axes_list)):
		fig.delaxes(axes_list[idx])

	plt.tight_layout()
	fig.savefig(output_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return output_path


def create_themes_by_model_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	configs_or_groups = summary.get("configurations", summary.get("groups", {}))
	model_theme_counts: dict[str, Counter[str]] = defaultdict(Counter)
	for config_key, config_summary in configs_or_groups.items():
		parts = str(config_key).split(" | ")
		model = parts[2] if len(parts) >= 3 else config_key
		for theme_name, theme_data in config_summary["themeAnalysis"]["themes"].items():
			count = theme_data.get("count", 0) if isinstance(theme_data, dict) else 0
			model_theme_counts[model][theme_name] += count

	return create_top_items_grid(
		model_theme_counts,
		output_dir / "themes-by-model.png",
		"Top themes",
		"No themes",
		"#6A5DAD",
	)


def create_difficulty_ranking_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	configs_or_groups = summary.get("configurations", summary.get("groups", {}))
	config_names = list(configs_or_groups.keys())
	if not config_names:
		return None

	model_colors = {
		"openai": "#4C78A8",
		"mistralai": "#F58518",
		"moonshotai": "#54A24B",
		"unknown": "#BAB0AC"
	}

	fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)
	configs_short = [name.replace(" | ", "\\n") for name in config_names]
	average_swaps = []
	follows_counts = []
	colors = []

	for name in config_names:
		bucket = configs_or_groups[name]["difficultyRanking"]
		data_points = bucket["dataPoints"] or 1
		average_swaps.append(bucket["totalSwapsNeeded"] / data_points)
		follows_counts.append(bucket["followsProgression"])
		
		parts = name.split(" | ")
		model = parts[2] if len(parts) >= 3 else "unknown"
		colors.append(model_colors.get(model.lower(), model_colors["unknown"]))

	axes[0].bar(configs_short, average_swaps, color=colors)
	axes[0].set_title("Average swaps needed for difficulty progression")
	axes[0].set_ylabel("Average swaps")
	axes[0].grid(axis="y", alpha=0.2)

	axes[1].bar(configs_short, follows_counts, color=colors)
	axes[1].set_title("Difficulty rankings that follow expected progression")
	axes[1].set_ylabel("Exams")
	axes[1].grid(axis="y", alpha=0.2)

	for ax in axes:
		for label in ax.get_xticklabels():
			label.set_rotation(20)
			label.set_ha("right")

	plt.tight_layout()
	difficulty_path = output_dir / "difficulty-ranking-by-config.png"
	fig.savefig(difficulty_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return difficulty_path


def create_parameter_statistics_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	configs_or_groups = summary.get("configurations", summary.get("groups", {}))
	config_names = list(configs_or_groups.keys())
	if not config_names:
		return None

	model_colors = {
		"openai": "#4C78A8",
		"mistralai": "#F58518",
		"moonshotai": "#54A24B",
		"unknown": "#BAB0AC"
	}

	configs_short = [name.replace(" | ", "\\n") for name in config_names]
	avg_param_counts = [
		configs_or_groups[name]["functionParameterCount"]["sumAverageParamCounts"]
		/ (configs_or_groups[name]["functionParameterCount"]["dataPoints"] or 1)
		for name in config_names
	]
	parameter_violations = [
		configs_or_groups[name]["functionParameterCount"]["totalViolations"]
		for name in config_names
	]
	colors = []

	for name in config_names:
		parts = name.split(" | ")
		model = parts[2] if len(parts) >= 3 else "unknown"
		colors.append(model_colors.get(model.lower(), model_colors["unknown"]))

	fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)
	fig.suptitle("Function parameter statistics", fontsize=14, fontweight="bold")

	axes[0].bar(configs_short, avg_param_counts, color=colors)
	axes[0].set_title("Average parameter count per function")
	axes[0].set_ylabel("Avg parameters")
	axes[0].grid(axis="y", alpha=0.2)

	axes[1].bar(configs_short, parameter_violations, color=colors)
	axes[1].set_title("Parameter count violations")
	axes[1].set_ylabel("Violations")
	axes[1].grid(axis="y", alpha=0.2)

	for ax in axes:
		for label in ax.get_xticklabels():
			label.set_rotation(20)
			label.set_ha("right")

	plt.tight_layout()
	parameter_stats_path = output_dir / "function-parameter-statistics.png"
	fig.savefig(parameter_stats_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return parameter_stats_path


def create_solution_validity_chart(summary: dict[str, Any], output_dir: Path) -> Path | None:
	configs_or_groups = summary.get("configurations", summary.get("groups", {}))
	config_names = list(configs_or_groups.keys())
	if not config_names:
		return None

	model_colors = {
		"openai": "#4C78A8",
		"mistralai": "#F58518",
		"moonshotai": "#54A24B",
		"unknown": "#BAB0AC"
	}

	fig, axes = plt.subplots(1, 2, figsize=(16, 6))
	configs_short = [name.replace(" | ", "\\n") for name in config_names]

	# Calculate percentages and confidence scores
	invalid_percentages = []
	confidence_scores = []
	colors = []

	for name in config_names:
		validity_bucket = configs_or_groups[name]["referenceSolutionValidity"]
		valid = validity_bucket["validSolutions"]
		invalid = validity_bucket["invalidSolutions"]
		total = valid + invalid
		total_verifications = validity_bucket["totalVerifications"]
		total_failures = validity_bucket["totalFailures"]

		if total > 0:
			invalid_pct = (invalid / total) * 100
			invalid_percentages.append(invalid_pct)
		else:
			invalid_percentages.append(0)

		# Confidence: how certain are we about the validity results?
		# Based on consensus among verification runs
		# If all runs agree (all pass or all fail), confidence is high
		# If runs disagree, confidence is low
		total_checks = total_verifications + total_failures
		if total_checks > 0:
			# Confidence is the percentage of runs that agree with the majority
			consensus = max(total_verifications, total_failures)
			confidence = (consensus / total_checks) * 100
			confidence_scores.append(confidence)
		else:
			confidence_scores.append(0)

		parts = name.split(" | ")
		model = parts[2] if len(parts) >= 3 else "unknown"
		colors.append(model_colors.get(model.lower(), model_colors["unknown"]))

	axes[0].bar(configs_short, invalid_percentages, color=colors)
	axes[0].set_title("Percentage of invalid solutions")
	axes[0].set_ylabel("Invalid (%)")
	axes[0].set_ylim(0, 100)
	axes[0].grid(axis="y", alpha=0.2)

	axes[1].bar(configs_short, confidence_scores, color=colors)
	axes[1].set_title("Confidence score (run consensus)")
	axes[1].set_ylabel("Confidence (%)")
	axes[1].set_ylim(0, 100)
	axes[1].grid(axis="y", alpha=0.2)

	for ax in axes:
		for label in ax.get_xticklabels():
			label.set_rotation(20)
			label.set_ha("right")

	plt.tight_layout()
	validity_path = output_dir / "solution-validity-by-config.png"
	fig.savefig(validity_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	return validity_path


def save_summary_visualizations(summary: dict[str, Any], output_dir: Path) -> list[Path]:
	output_dir.mkdir(parents=True, exist_ok=True)
	saved_paths: list[Path] = []

	configurations = summary.get("configurations", summary.get("groups", {}))
	config_names = list(configurations.keys())

	if not config_names:
		return saved_paths

	analysis_runs = [configurations[name]["analysisRuns"] for name in config_names]
	disallowed_violations = [
		configurations[name]["noDisallowedConstructs"]["withViolations"] for name in config_names
	]
	progression_calls = [
		configurations[name]["functionProgression"]["totalProgressionCalls"]
		for name in config_names
	]
	ast_failures = [
		configurations[name]["astParseFailure"]["totalFailures"] for name in config_names
	]

	fig, axes = plt.subplots(2, 3, figsize=(18, 10))
	fig.suptitle("Analysis results overview", fontsize=14, fontweight="bold")

	configs_short = [name.replace(" | ", "\\n") for name in config_names]

	axes[0, 0].bar(configs_short, analysis_runs, color="#4C78A8")
	axes[0, 0].set_title("Analysis runs per configuration")
	axes[0, 0].set_ylabel("Runs")
	axes[0, 0].grid(axis="y", alpha=0.2)

	axes[0, 1].bar(configs_short, disallowed_violations, color="#E45756")
	axes[0, 1].set_title("Disallowed construct violations")
	axes[0, 1].set_ylabel("Violations")
	axes[0, 1].grid(axis="y", alpha=0.2)

	axes[0, 2].bar(configs_short, ast_failures, color="#F58518")
	axes[0, 2].set_title("AST parse failures")
	axes[0, 2].set_ylabel("Failures")
	axes[0, 2].grid(axis="y", alpha=0.2)

	axes[1, 0].bar(configs_short, progression_calls, color="#54A24B")
	axes[1, 0].set_title("Function progression calls")
	axes[1, 0].set_ylabel("Calls")
	axes[1, 0].grid(axis="y", alpha=0.2)

	parameter_violations = [
		configurations[name]["functionParameterCount"]["totalViolations"] for name in config_names
	]
	axes[1, 1].bar(configs_short, parameter_violations, color="#BAB0AC")
	axes[1, 1].set_title("Function parameter violations")
	axes[1, 1].set_ylabel("Violations")
	axes[1, 1].grid(axis="y", alpha=0.2)

	theme_counts = [
		len(configurations[name]["themeAnalysis"]["themes"]) for name in config_names
	]
	axes[1, 2].bar(configs_short, theme_counts, color="#B6992D")
	axes[1, 2].set_title("Unique themes found")
	axes[1, 2].set_ylabel("Themes")
	axes[1, 2].grid(axis="y", alpha=0.2)

	for ax in axes.flat:
		for label in ax.get_xticklabels():
			label.set_rotation(20)
			label.set_ha("right")

	plt.tight_layout()
	overview_path = output_dir / "analysis-overview.png"
	fig.savefig(overview_path, dpi=150, bbox_inches="tight")
	plt.close(fig)
	saved_paths.append(overview_path)

	constructs_path = create_config_constructs_chart(summary, output_dir)
	if constructs_path:
		saved_paths.append(constructs_path)

	themes_path = create_themes_chart(summary, output_dir)
	if themes_path:
		saved_paths.append(themes_path)

	parameter_stats_path = create_parameter_statistics_chart(summary, output_dir)
	if parameter_stats_path:
		saved_paths.append(parameter_stats_path)

	theme_keywords_path = create_theme_keywords_chart(summary, output_dir)
	if theme_keywords_path:
		saved_paths.append(theme_keywords_path)

	theme_keywords_by_config_path = create_theme_keywords_by_config_chart(summary, output_dir)
	if theme_keywords_by_config_path:
		saved_paths.append(theme_keywords_by_config_path)

	themes_by_config_path = create_themes_by_config_chart(summary, output_dir)
	if themes_by_config_path:
		saved_paths.append(themes_by_config_path)

	difficulty_path = create_difficulty_ranking_chart(summary, output_dir)
	if difficulty_path:
		saved_paths.append(difficulty_path)

	validity_path = create_solution_validity_chart(summary, output_dir)
	if validity_path:
		saved_paths.append(validity_path)

	return saved_paths

def main() -> None:
	parser = argparse.ArgumentParser(
		description="Load and summarize all analysis result files in backend/analysis-results."
	)
	parser.add_argument(
		"--results-dir",
		type=Path,
		default=get_default_results_dir(),
		help="Directory containing the analysis result JSON files.",
	)
	parser.add_argument(
		"--output",
		type=Path,
		default=None,
		help="Optional path to write the summary JSON to.",
	)
	parser.add_argument(
		"--visualize-dir",
		type=Path,
		default=get_default_results_dir() / "visualizations",
		help="Directory where charts will be saved.",
	)
	parser.add_argument(
		"--group-by",
		type=str,
		default="configuration",
		choices=["configuration", "model", "chainType", "knowledgeBase", "theme"],
		help="How to group the analysis results. Options: configuration, model, chainType, knowledgeBase, theme",
	)
	args = parser.parse_args()

	results = load_analysis_results(args.results_dir)
	summary = summarize_results(results, group_by=args.group_by)
	output = format_summary(summary)

	if args.output is not None:
		args.output.parent.mkdir(parents=True, exist_ok=True)
		args.output.write_text(output, encoding="utf-8")

	saved_visualizations = save_summary_visualizations(summary, args.visualize_dir)
	for visualization_path in saved_visualizations:
		print(f"Saved visualization: {visualization_path}")


if __name__ == "__main__":
	main()
