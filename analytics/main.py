#!/usr/bin/env python3
"""
Enhanced exam data analyzer with improved visualizations.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from analyzer import ExamDataAnalyzer


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze AI-generated programming exam data with enhanced visualizations"
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=Path(__file__).parent.parent / "analysis-results",
        help="Directory containing analysis result JSON files",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).parent / "output",
        help="Directory to save visualization outputs",
    )
    args = parser.parse_args()

    analyzer = ExamDataAnalyzer(args.results_dir)
    analyzer.run(args.output_dir)


if __name__ == "__main__":
    main()
