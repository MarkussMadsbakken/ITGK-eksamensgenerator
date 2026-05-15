from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns


class MetricPlotsMixin:
    def plot_task_count(self, output_dir: Path) -> None:
        import pandas as pd

        output_dir.mkdir(parents=True, exist_ok=True)

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]
        model_colors = self.get_model_colors()

        rows = []
        for s in self.config_stats.values():
            for exam in s.exam_progression_info:
                rows.append({
                    "chain_type": s.chain_type,
                    "model": s.model,
                    "task_count": exam.total_tasks,
                })
        df = pd.DataFrame(rows)

        custom_palette = {m: c for m, c in model_colors.items() if m in df["model"].values}
        chain_labels = [self.get_chain_display_name(c) for c in chain_order]

        _fig, ax = plt.subplots(figsize=(11, 6))

        sns.violinplot(
            data=df,
            x="chain_type",
            y="task_count",
            hue="model",
            order=chain_order,
            hue_order=model_order,
            palette=custom_palette,
            inner=None,
            cut=0,
            dodge=True,
            bw_adjust=0.7,
            linewidth=1,
            alpha=0.5,
            ax=ax,
        )
        sns.stripplot(
            data=df,
            x="chain_type",
            y="task_count",
            hue="model",
            order=chain_order,
            hue_order=model_order,
            palette=custom_palette,
            dodge=True,
            jitter=0.08,
            alpha=0.85,
            size=4,
            linewidth=0.3,
            edgecolor="gray",
            ax=ax,
        )

        handles, labels = ax.get_legend_handles_labels()
        n = len(custom_palette)
        ax.legend(handles[:n], [self.get_legend_model_name(l) for l in labels[:n]],
                  title="Modell", loc="upper right")

        ax.set_xticks(range(len(chain_order)))
        ax.set_xticklabels(chain_labels)
        ax.set_xlabel("")
        ax.set_ylabel("Oppgaver per eksamen")
        ax.set_title("Oppgavedistribusjon per konfigurasjon", fontsize=13, fontweight="bold")
        ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
        ax.grid(axis="y", alpha=0.3)
        plt.tight_layout()

        path = output_dir / "task_count.png"
        plt.savefig(path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved task count: {path}")

    def plot_difficulty_analysis(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]
        model_colors = self.get_model_colors()

        stats_lookup = {
            (s.chain_type, s.model): s for s in self.config_stats.values()
        }

        _fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))

        # --- Panel 1: Grouped bar chart (average swaps needed) ---
        x = np.arange(len(chain_order))
        bar_width = 0.25
        offsets = np.array([-bar_width, 0, bar_width])

        for i, model in enumerate(model_order):
            avgs = []
            for chain_type in chain_order:
                s = stats_lookup.get((chain_type, model))
                if s and s.difficulty_total > 0:
                    avgs.append(s.difficulty_total_swaps / s.difficulty_total)
                else:
                    avgs.append(0.0)
            bars = ax1.bar(
                x + offsets[i], avgs, bar_width,
                label=self.get_legend_model_name(model),
                color=model_colors.get(model, "#7f7f7f"),
            )
            for bar, avg in zip(bars, avgs):
                if avg > 0:
                    ax1.text(
                        bar.get_x() + bar.get_width() / 2,
                        bar.get_height() + 0.02,
                        f"{avg:.2f}",
                        ha="center", va="bottom", fontsize=8,
                    )

        ax1.set_xticks(x)
        ax1.set_xticklabels([self.get_chain_display_name(ct) for ct in chain_order])
        ax1.set_ylabel("Gjennomsnittlig antall bytter")
        ax1.set_title("Gjennomsnittlig antall bytter for å korrigere\nvanskelighetsgradsprogresjonen", fontsize=12, fontweight="bold")
        ax1.legend(title="Modell")
        ax1.grid(axis="y", alpha=0.3)

        # --- Panel 2: Swap distribution (stacked bar) ---
        max_swaps = max(
            (k for s in self.config_stats.values() for k in s.difficulty_swap_distribution),
            default=0,
        )
        cmap = plt.get_cmap("RdYlGn_r")
        swap_colors = {k: cmap(k / max(max_swaps, 1)) for k in range(max_swaps + 1)}

        positions = []
        counts_by_swaps: dict[int, list[float]] = {k: [] for k in range(max_swaps + 1)}
        group_centers = []
        bar_labels = []
        pos = 0

        for chain_type in chain_order:
            group_positions = []
            for model in model_order:
                s = stats_lookup.get((chain_type, model))
                if s is None or s.difficulty_total == 0:
                    continue
                total = s.difficulty_total
                for k in range(max_swaps + 1):
                    counts_by_swaps[k].append(
                        s.difficulty_swap_distribution.get(k, 0) / total * 100
                    )
                group_positions.append(pos)
                positions.append(pos)
                bar_labels.append(self.get_legend_model_name(model))
                pos += 1
            if group_positions:
                group_centers.append((np.mean(group_positions), self.get_chain_display_name(chain_type)))
            pos += 1  # gap between groups

        x2 = np.array(positions)
        bottom = np.zeros(len(positions))
        for k in range(max_swaps + 1):
            values = np.array(counts_by_swaps[k])
            if values.sum() > 0:
                label = f"{k} bytte{'r' if k != 1 else ''}" + (" (korrekt)" if k == 0 else "")
                ax2.bar(x2, values, bottom=bottom, label=label, color=swap_colors[k])
                bottom += values

        ax2.set_xticks(x2)
        ax2.set_xticklabels(bar_labels, fontsize=7)
        for center, label in group_centers:
            ax2.text(center, -8, label, ha="center", va="top", fontsize=10,
                     fontweight="bold", transform=ax2.transData, clip_on=False)
        ax2.set_ylabel("% av eksamener")
        ax2.set_ylim(0, 115)
        ax2.set_title("Vanskelighetsgradsprogresjon\nByttefordeling", fontsize=12, fontweight="bold")
        ax2.legend(fontsize=9, bbox_to_anchor=(1.01, 1), loc="upper left", borderaxespad=0)
        ax2.grid(axis="y", alpha=0.3)

        plt.suptitle("Vanskelighetsgradsprogresjonsanalyse", fontsize=14, fontweight="bold")
        plt.tight_layout()

        path = output_dir / "difficulty_analysis.png"
        plt.savefig(path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved difficulty analysis: {path}")

    def plot_solution_validity_analysis(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]
        model_colors = self.get_model_colors()

        stats_lookup = {
            (s.chain_type, s.model): s for s in self.config_stats.values()
        }

        _fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))

        # --- Panel 1: Grouped bar chart ---
        x = np.arange(len(chain_order))
        bar_width = 0.25
        offsets = np.array([-bar_width, 0, bar_width])

        for i, model in enumerate(model_order):
            rates = [
                (stats_lookup[(ct, model)].solution_validity.pass_rate
                 if (ct, model) in stats_lookup else 0.0)
                for ct in chain_order
            ]
            bars = ax1.bar(
                x + offsets[i], rates, bar_width,
                label=self.get_legend_model_name(model),
                color=model_colors.get(model, "#7f7f7f"),
            )
            for bar, rate in zip(bars, rates):
                if rate > 0:
                    ax1.text(
                        bar.get_x() + bar.get_width() / 2,
                        bar.get_height() + 0.8,
                        f"{rate:.1f}%",
                        ha="center", va="bottom", fontsize=8,
                    )

        ax1.set_xticks(x)
        ax1.set_xticklabels([self.get_chain_display_name(ct) for ct in chain_order])
        ax1.set_ylabel("Beståttprosent (%)")
        ax1.set_ylim(0, 115)
        ax1.set_title("Andel gyldige løsninger", fontsize=12, fontweight="bold")
        ax1.legend(title="Modell")
        ax1.grid(axis="y", alpha=0.3)

        # --- Panel 2: Attempt failure distribution (stacked bar, grouped by chain type) ---
        failure_colors = {
            0: "#2ca02c",
            1: "#ffdd57",
            2: "#ff7f0e",
            3: "#d62728",
        }
        failure_labels = {
            0: "0/3 mislyktes",
            1: "1/3 mislyktes",
            2: "2/3 mislyktes",
            3: "3/3 mislyktes",
        }

        positions: list[int] = []
        bar_labels: list[str] = []
        counts_by_failure: dict[int, list[float]] = {k: [] for k in range(4)}
        group_centers: list[tuple[float, str]] = []
        pos = 0

        for chain_type in chain_order:
            group_positions: list[int] = []
            for model in model_order:
                s = stats_lookup.get((chain_type, model))
                if s is None:
                    continue
                total = s.solution_validity.total or 1
                for k in range(4):
                    counts_by_failure[k].append(
                        s.solution_attempt_distribution.get(k, 0) / total * 100
                    )
                bar_labels.append(self.get_legend_model_name(model))
                group_positions.append(pos)
                positions.append(pos)
                pos += 1
            if group_positions:
                group_centers.append((float(np.mean(group_positions)), self.get_chain_display_name(chain_type)))
            pos += 0.5  # gap between groups

        x2 = np.array(positions)
        bottom = np.zeros(len(positions))
        for k in range(4):
            values = np.array(counts_by_failure[k])
            if values.sum() > 0:
                ax2.bar(x2, values, bottom=bottom, label=failure_labels[k], color=failure_colors[k])
                bottom += values

        ax2.set_xticks(x2)
        ax2.set_xticklabels(bar_labels, fontsize=9)
        for center, label in group_centers:
            ax2.text(center, -8, label, ha="center", va="top", fontsize=10,
                     fontweight="bold", transform=ax2.transData, clip_on=False)
        ax2.set_ylabel("% av eksamener")
        ax2.set_ylim(0, 115)
        ax2.set_title("Antall mislykkede verifiseringsforsøk per konfigurasjon", fontsize=12, fontweight="bold")
        ax2.legend(fontsize=9, bbox_to_anchor=(1.01, 1), loc="upper left", borderaxespad=0)
        ax2.grid(axis="y", alpha=0.3)

        plt.suptitle("Analyse av fasitgyldighet", fontsize=14, fontweight="bold")
        plt.tight_layout()

        path = output_dir / "solution_validity_analysis.png"
        plt.savefig(path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved solution validity analysis: {path}")

    def plot_disallowed_constructs_analysis(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]
        model_colors = self.get_model_colors()

        stats_lookup = {
            (s.chain_type, s.model): s for s in self.config_stats.values()
        }

        # --- Figure 1: Grouped bar chart (pass rate) ---
        fig, ax = plt.subplots(figsize=(12, 6))

        x = np.arange(len(chain_order))
        bar_width = 0.25
        offsets = np.array([-bar_width, 0, bar_width])

        for i, model in enumerate(model_order):
            rates = [
                (stats_lookup[(ct, model)].no_disallowed_constructs.pass_rate
                 if (ct, model) in stats_lookup else 0.0)
                for ct in chain_order
            ]
            bars = ax.bar(
                x + offsets[i], rates, bar_width,
                label=self.get_legend_model_name(model),
                color=model_colors.get(model, "#7f7f7f"),
            )
            for bar, rate in zip(bars, rates):
                if rate > 0:
                    ax.text(
                        bar.get_x() + bar.get_width() / 2,
                        bar.get_height() + 0.8,
                        f"{rate:.1f}%",
                        ha="center", va="bottom", fontsize=8,
                    )

        ax.set_xticks(x)
        ax.set_xticklabels([self.get_chain_display_name(ct) for ct in chain_order])
        ax.set_ylabel("Andel bestått (%)")
        ax.set_ylim(0, 115)
        ax.set_title("Andel oppgaver innenfor pensum per konfigurasjon", fontsize=13, fontweight="bold")
        ax.legend(title="Modell")
        ax.grid(axis="y", alpha=0.3)
        plt.tight_layout()

        path1 = output_dir / "disallowed_constructs_pass_rate.png"
        plt.savefig(path1, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved disallowed constructs pass rate: {path1}")

        # --- Figure 2: 3x3 grid of top constructs per config ---
        fig = plt.figure(figsize=(20, 14))
        gs = fig.add_gridspec(3, 3, hspace=0.4, wspace=0.3)

        for model_idx, model in enumerate(model_order):
            for chain_idx, chain_type in enumerate(chain_order):
                ax = fig.add_subplot(gs[chain_idx, model_idx])
                s = stats_lookup.get((chain_type, model))
                model_display = self.get_short_model_name(model)

                if s and s.disallowed_constructs:
                    top = sorted(
                        s.disallowed_constructs.items(), key=lambda x: x[1], reverse=True
                    )[:10]
                    constructs, counts = zip(*top)
                    sns.barplot(x=list(counts), y=list(constructs), palette="rocket", ax=ax)
                    ax.set_title(f"{model_display} / {self.get_chain_display_name(chain_type)}", fontsize=11, fontweight="bold")
                    ax.set_xlabel("Antall")
                    ax.set_ylabel("Nodetype")
                    ax.grid(axis="x", alpha=0.3)
                else:
                    ax.set_title(f"{model_display} / {self.get_chain_display_name(chain_type)}", fontsize=11, fontweight="bold")
                    ax.text(0.5, 0.5, "Ingen feil", ha="center", va="center",
                            transform=ax.transAxes, fontsize=10, color="green")
                    ax.set_xticks([])
                    ax.set_yticks([])

        plt.suptitle("Vanligste forbudte AST-noder per konfigurasjon", fontsize=14, fontweight="bold")

        path2 = output_dir / "disallowed_constructs_by_config.png"
        plt.savefig(path2, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved disallowed constructs by config: {path2}")

    def plot_parameter_count_analysis(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]
        model_colors = self.get_model_colors()

        stats_lookup = {
            (s.chain_type, s.model): s for s in self.config_stats.values()
        }

        _fig, axes = plt.subplots(1, 3, figsize=(22, 7))

        # --- Panel 1: Grouped bar chart (pass rate) ---
        ax1 = axes[0]
        x = np.arange(len(chain_order))
        bar_width = 0.25
        offsets = np.array([-bar_width, 0, bar_width])

        for i, model in enumerate(model_order):
            rates = [
                (stats_lookup[(ct, model)].function_parameter_count.pass_rate
                 if (ct, model) in stats_lookup else 0.0)
                for ct in chain_order
            ]
            bars = ax1.bar(
                x + offsets[i], rates, bar_width,
                label=self.get_legend_model_name(model),
                color=model_colors.get(model, "#7f7f7f"),
            )
            for bar, rate in zip(bars, rates):
                if rate > 0:
                    ax1.text(
                        bar.get_x() + bar.get_width() / 2,
                        bar.get_height() + 0.8,
                        f"{rate:.1f}%",
                        ha="center", va="bottom", fontsize=8,
                    )

        ax1.set_xticks(x)
        ax1.set_xticklabels([self.get_chain_display_name(ct) for ct in chain_order])
        ax1.set_ylabel("Andel bestått (%)")
        ax1.set_ylim(0, 115)
        ax1.set_title("Beståttrate for parameterantall\n(< 6 parametere per funksjon)", fontsize=12, fontweight="bold")
        ax1.legend(title="Modell")
        ax1.grid(axis="y", alpha=0.3)

        # --- Panel 2: Box plot of average param counts per config ---
        ax2 = axes[1]
        positions = []
        box_data = []
        box_colors = []
        group_centers = []
        pos = 1

        for chain_type in chain_order:
            group_positions = []
            for model in model_order:
                s = stats_lookup.get((chain_type, model))
                if s and s.all_param_counts:
                    box_data.append(s.all_param_counts)
                    box_colors.append(model_colors.get(model, "#7f7f7f"))
                    group_positions.append(pos)
                    positions.append(pos)
                    pos += 1
            if group_positions:
                group_centers.append((np.mean(group_positions), self.get_chain_display_name(chain_type)))
            pos += 1  # gap between groups

        if box_data:
            bp = ax2.boxplot(box_data, positions=positions, patch_artist=True, widths=0.6)
            for patch, color in zip(bp["boxes"], box_colors):
                patch.set_facecolor(color)
                patch.set_alpha(0.7)

            from matplotlib.patches import Patch
            legend_handles = [
                Patch(facecolor=model_colors.get(model, "#7f7f7f"), alpha=0.7,
                      label=self.get_legend_model_name(model))
                for model in model_order
            ]
            ax2.axhline(y=5, color="red", linestyle="--", alpha=0.7, label="Grenseverdi (5)")
            legend_handles.append(
                plt.Line2D([0], [0], color="red", linestyle="--", alpha=0.7, label="Grenseverdi (5)")
            )
            max_val = max(v for d in box_data for v in d)
            ax2.set_ylim(0, max_val + 0.5)
            ax2.set_xticks([c for c, _ in group_centers])
            ax2.set_xticklabels([label for _, label in group_centers], fontsize=10)
            ax2.set_ylabel("Parameterantall")
            ax2.set_title("Distribusjon av parameterantall", fontsize=12, fontweight="bold")
            ax2.legend(handles=legend_handles, title="Modell", fontsize=8, loc="upper right")
            ax2.grid(axis="y", alpha=0.3)

        # --- Panel 3: Violation severity (param count distribution) ---
        ax3 = axes[2]
        violation_counts: defaultdict = defaultdict(lambda: defaultdict(int))

        for model in model_order:
            for chain_type in chain_order:
                s = stats_lookup.get((chain_type, model))
                if s:
                    for v in s.param_violations:
                        violation_counts[model][v["paramCount"]] += 1

        if any(violation_counts.values()):
            all_param_counts = sorted({
                pc
                for model_counts in violation_counts.values()
                for pc in model_counts.keys()
            })
            x3 = np.arange(len(all_param_counts))
            bar_width3 = 0.25
            offsets3 = np.array([-bar_width3, 0, bar_width3])

            for i, model in enumerate(model_order):
                counts = [violation_counts[model].get(pc, 0) for pc in all_param_counts]
                ax3.bar(
                    x3 + offsets3[i], counts, bar_width3,
                    label=self.get_legend_model_name(model),
                    color=model_colors.get(model, "#7f7f7f"),
                )

            ax3.set_xticks(x3)
            ax3.set_xticklabels([str(pc) for pc in all_param_counts])
            ax3.set_xlabel("Parameterantall")
            ax3.set_ylabel("Antall avvik")
            ax3.set_title("Parameterantall for funksjoner med avvik", fontsize=12, fontweight="bold")
            ax3.legend(title="Modell")
            ax3.grid(axis="y", alpha=0.3)
        else:
            ax3.text(0.5, 0.5, "Ingen avvik funnet", ha="center", va="center",
                     transform=ax3.transAxes, fontsize=12, color="green")
            ax3.set_title("Parameterantall for funksjoner med avvik", fontsize=12, fontweight="bold")

        plt.suptitle("Analyse av funksjonsparametre", fontsize=14, fontweight="bold")
        plt.tight_layout()

        path = output_dir / "parameter_count_analysis.png"
        plt.savefig(path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved parameter count analysis: {path}")
