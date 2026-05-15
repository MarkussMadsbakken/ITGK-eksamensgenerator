from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


class GenerationPlotsMixin:
    def plot_generation_cost(self, output_dir: Path) -> None:
        """Generation time per exam (violin) + token usage per exam (stacked bar) + time per completion token (violin)."""
        output_dir.mkdir(parents=True, exist_ok=True)

        if not self.generation_stats:
            print("No generation stats available. Skipping generation cost plot.")
            return

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]
        model_colors = self.get_model_colors()

        # Build per-generation rows normalised by examsGenerated
        rows = []
        for gs in self.generation_stats.values():
            for time_ms, prompt, completion in zip(
                gs.generation_times_ms,
                gs.prompt_tokens,
                gs.completion_tokens,
            ):
                rows.append({
                    "chain_type": gs.chain_type,
                    "model": gs.model,
                    "time_per_exam_s": time_ms / 60000,
                    "prompt_per_exam": prompt,
                    "completion_per_exam": completion,
                    "ms_per_completion_token": (time_ms / completion) if completion > 0 else None,
                })

        df = pd.DataFrame(rows)
        if df.empty:
            print("No generation cost data. Skipping.")
            return

        custom_palette = {m: c for m, c in model_colors.items() if m in df["model"].values}

        _fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(22, 7))

        # --- Panel 1: Generation time per exam (violin + strip) ---
        sns.violinplot(
            data=df, x="chain_type", y="time_per_exam_s", hue="model",
            order=chain_order, hue_order=model_order,
            palette=custom_palette, inner=None, cut=0, dodge=True,
            bw_adjust=0.7, linewidth=1, alpha=0.5, ax=ax1,
        )
        sns.stripplot(
            data=df, x="chain_type", y="time_per_exam_s", hue="model",
            order=chain_order, hue_order=model_order,
            palette=custom_palette, dodge=True, jitter=0.08,
            alpha=0.85, size=4, linewidth=0.3, edgecolor="gray", ax=ax1,
        )
        handles, labels = ax1.get_legend_handles_labels()
        n = len(custom_palette)
        ax1.legend(handles[:n], [self.get_legend_model_name(l) for l in labels[:n]],
                   title="Modell", loc="upper left")
        ax1.set_xticks(range(len(chain_order)))
        ax1.set_xticklabels([self.get_chain_display_name(c) for c in chain_order])
        ax1.set_xlabel("")
        ax1.set_ylabel("Minutter per eksamen")
        ax1.set_title("Generasjonstid per eksamen", fontsize=12, fontweight="bold")
        ax1.grid(axis="y", alpha=0.3)

        # --- Panel 2: Avg token usage per exam (stacked bar, grouped by chain type) ---
        stats_lookup = {(gs.chain_type, gs.model): gs for gs in self.generation_stats.values()}

        positions: list[int] = []
        prompt_avgs: list[float] = []
        completion_avgs: list[float] = []
        bar_colors: list[str] = []
        bar_labels: list[str] = []
        group_centers: list[tuple[float, str]] = []
        pos = 0

        for chain_type in chain_order:
            group_positions: list[int] = []
            for model in model_order:
                gs = stats_lookup.get((chain_type, model))
                if gs is None or not gs.prompt_tokens:
                    continue
                avg_prompt = float(np.mean(gs.prompt_tokens))
                avg_completion = float(np.mean(gs.completion_tokens))
                prompt_avgs.append(avg_prompt)
                completion_avgs.append(avg_completion)
                bar_colors.append(model_colors.get(model, "#7f7f7f"))
                bar_labels.append(self.get_legend_model_name(model))
                group_positions.append(pos)
                positions.append(pos)
                pos += 1
            if group_positions:
                group_centers.append((float(np.mean(group_positions)), self.get_chain_display_name(chain_type)))
            pos += 1  # gap between groups

        if positions:
            x2 = np.array(positions)
            prompt_arr = np.array(prompt_avgs)
            completion_arr = np.array(completion_avgs)

            ax2.bar(x2, prompt_arr, color=bar_colors, alpha=0.9)
            ax2.bar(x2, completion_arr, bottom=prompt_arr, color=bar_colors, alpha=0.45, hatch="//")

            max_val = float((prompt_arr + completion_arr).max())
            ax2.set_ylim(0, max_val * 1.15)
            ax2.set_xticks(x2)
            ax2.set_xticklabels(bar_labels, fontsize=8)

            for center, label in group_centers:
                ax2.text(
                    center, -max_val * 0.08, label,
                    ha="center", va="top", fontsize=10, fontweight="bold",
                    transform=ax2.transData, clip_on=False,
                )

            ax2.set_ylabel("Gjennomsnittlig tokens per eksamen")
            ax2.set_title("Tokenbruk per eksamen", fontsize=12, fontweight="bold")
            ax2.grid(axis="y", alpha=0.3)

            from matplotlib.patches import Patch
            legend_handles = [
                Patch(facecolor=model_colors.get(m, "#7f7f7f"), alpha=0.9,
                      label=self.get_legend_model_name(m))
                for m in model_order if any(
                    gs.model == m for gs in self.generation_stats.values()
                )
            ] + [
                Patch(facecolor="gray", alpha=0.9, label="Prompt"),
                Patch(facecolor="gray", alpha=0.45, hatch="//", label="Completion"),
            ]
            ax2.legend(handles=legend_handles, fontsize=8, loc="upper right")

        # --- Panel 3: Time per completion token (violin + strip) ---
        df_speed = df.dropna(subset=["ms_per_completion_token"])
        if not df_speed.empty:
            sns.violinplot(
                data=df_speed, x="chain_type", y="ms_per_completion_token", hue="model",
                order=chain_order, hue_order=model_order,
                palette=custom_palette, inner=None, cut=0, dodge=True,
                bw_adjust=0.7, linewidth=1, alpha=0.5, ax=ax3,
            )
            sns.stripplot(
                data=df_speed, x="chain_type", y="ms_per_completion_token", hue="model",
                order=chain_order, hue_order=model_order,
                palette=custom_palette, dodge=True, jitter=0.08,
                alpha=0.85, size=4, linewidth=0.3, edgecolor="gray", ax=ax3,
            )
            handles, labels = ax3.get_legend_handles_labels()
            n = len(custom_palette)
            ax3.legend(handles[:n], [self.get_legend_model_name(l) for l in labels[:n]],
                       title="Modell", loc="upper left")
            ax3.set_xticks(range(len(chain_order)))
            ax3.set_xticklabels([self.get_chain_display_name(c) for c in chain_order])
            ax3.set_xlabel("")
            ax3.set_ylabel("ms per genereringstoken")
            ax3.set_title("Gjennomsnittlig tid per genereringstoken", fontsize=12, fontweight="bold")
            ax3.grid(axis="y", alpha=0.3)

        plt.suptitle("Generasjonskostnadsanalyse", fontsize=14, fontweight="bold")
        plt.tight_layout()

        path = output_dir / "generation_cost.png"
        plt.savefig(path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved generation cost: {path}")

    def plot_critique_analysis(self, output_dir: Path) -> None:
        """Critique rounds distribution + exam acceptance rate (multi-agent only)."""
        output_dir.mkdir(parents=True, exist_ok=True)

        ma_stats = [gs for gs in self.generation_stats.values() if gs.chain_type == "multi-agent"]
        if not ma_stats or not any(gs.critique_rounds for gs in ma_stats):
            print("No critique data available. Skipping critique analysis.")
            return

        model_order = ["openai", "mistralai", "moonshotai"]
        model_colors = self.get_model_colors()
        models_present = [m for m in model_order if any(gs.model == m for gs in ma_stats)]

        _fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

        # --- Panel 1: Critique rounds distribution (grouped bar) ---
        round_counts: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
        for gs in ma_stats:
            for r in gs.critique_rounds:
                round_counts[gs.model][r] += 1

        all_rounds = sorted({r for d in round_counts.values() for r in d})
        x1 = np.arange(len(all_rounds))
        n_m = len(models_present)
        bar_width = 0.7 / n_m
        offsets = np.linspace(-(n_m - 1) * bar_width / 2, (n_m - 1) * bar_width / 2, n_m)

        for i, model in enumerate(models_present):
            counts = [round_counts[model].get(r, 0) for r in all_rounds]
            ax1.bar(
                x1 + offsets[i], counts, bar_width,
                label=self.get_legend_model_name(model),
                color=model_colors.get(model, "#7f7f7f"),
            )

        ax1.set_xticks(x1)
        ax1.set_xticklabels([f"{r} forsøk" for r in all_rounds])
        ax1.set_xlabel("Antall kritikkrunder")
        ax1.set_ylabel("Antall eksamener generert")
        ax1.set_title("Generingsløkkedistribusjon", fontsize=12, fontweight="bold")
        ax1.legend(title="Modell")
        ax1.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
        ax1.grid(axis="y", alpha=0.3)

        # --- Panel 2: Exam acceptance rate per model ---
        acceptance_rows = []
        for model in models_present:
            model_gs = [gs for gs in ma_stats if gs.model == model]
            total = sum(len(gs.critique_rounds) for gs in model_gs)
            accepted = sum(1 for gs in model_gs for p in gs.critique_passes if p > 0)
            acceptance_rows.append({
                "model": model,
                "rate": (accepted / total * 100) if total > 0 else 0.0,
                "accepted": accepted,
                "total": total,
            })

        acc_df = pd.DataFrame(acceptance_rows)
        bars = ax2.bar(
            range(len(acc_df)),
            acc_df["rate"],
            color=[model_colors.get(m, "#7f7f7f") for m in acc_df["model"]],
            width=0.5,
        )
        for bar, row in zip(bars, acc_df.itertuples()):
            h = bar.get_height()
            ax2.text(
                bar.get_x() + bar.get_width() / 2,
                h + 1.5,
                f"{h:.1f}%\n({row.accepted}/{row.total})",
                ha="center", va="bottom", fontsize=9,
            )
        ax2.set_xticks(range(len(acc_df)))
        ax2.set_xticklabels([self.get_legend_model_name(m) for m in acc_df["model"]])
        ax2.set_ylabel("Beståttandel (%)")
        ax2.set_ylim(0, 115)
        ax2.set_title("Andel beståtte eksamener\n(% av generasjoner som ble godkjent)", fontsize=12, fontweight="bold")
        ax2.grid(axis="y", alpha=0.3)

        plt.suptitle("Kritikkløkkeanalyse", fontsize=14, fontweight="bold")
        plt.tight_layout()

        path = output_dir / "critique_analysis.png"
        plt.savefig(path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved critique analysis: {path}")
