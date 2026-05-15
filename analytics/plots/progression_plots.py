from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


class ProgressionPlotsMixin:
    def plot_progression_analysis(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        model_colors = self.get_model_colors()

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]

        fig = plt.figure(figsize=(18, 12))
        gs = fig.add_gridspec(2, 2, hspace=0.4, wspace=0.4, width_ratios=[1, 1],
                              left=0.15, right=0.95, top=0.90, bottom=0.08)

        progression_matrix = {}
        for stats in self.config_stats.values():
            config_label = f"{stats.chain_type}|{stats.model}"
            progression_matrix[config_label] = stats.progression_by_task.copy()

        all_tasks = set()
        for task_dict in progression_matrix.values():
            all_tasks.update(task_dict.keys())
        max_task = max(all_tasks) if all_tasks else 10
        task_range = range(1, max_task + 1)

        heatmap_data = []
        for config_label, task_counts in progression_matrix.items():
            for task_num in task_range:
                count = task_counts.get(task_num, 0)
                chain_type, model = config_label.split('|')
                heatmap_data.append({
                    'config_label': config_label,
                    'chain_type': chain_type,
                    'model': model,
                    'task_number': task_num,
                    'progression_count': count,
                })

        heatmap_df = pd.DataFrame(heatmap_data)
        heatmap_df['model_cat'] = pd.Categorical(heatmap_df['model'],
                                                  categories=model_order, ordered=True)
        heatmap_df['chain_type_cat'] = pd.Categorical(heatmap_df['chain_type'],
                                                       categories=chain_order, ordered=True)
        heatmap_df = heatmap_df.sort_values(['model_cat', 'chain_type_cat'])
        heatmap_df['task_number'] = heatmap_df['task_number'].astype(int)

        def format_config_label(chain_type: str, model: str) -> str:
            chain_display = self.get_chain_display_name(chain_type)
            model_display = self.get_short_model_name(model)
            return f"{model_display} ({chain_display})"

        heatmap_df['config_short'] = heatmap_df.apply(
            lambda row: format_config_label(row['chain_type'], row['model']), axis=1
        )

        ordered_labels = [
            format_config_label(chain, model)
            for model in model_order
            for chain in chain_order
        ]

        ax1 = fig.add_subplot(gs[0, :])
        heatmap_pivot = heatmap_df.pivot(index='config_short', columns='task_number',
                                         values='progression_count')
        heatmap_pivot = heatmap_pivot.reindex(
            [l for l in ordered_labels if l in heatmap_pivot.index]
        )

        sns.heatmap(heatmap_pivot, annot=True, cmap='YlOrRd', fmt='g',
                    linewidths=0.5, ax=ax1,
                    cbar_kws={"shrink": 0.6, "label": "Unike kall til tidligere funksjoner",
                          "location": "right", "pad": 0.02})

        fig.text(0.5, 0.94, "Funksjonsprogresjonsvarmekart",
                 ha='center', va='top', fontsize=14, fontweight='bold')

        ax1.set_xlabel("Oppgavenummer")
        ax1.set_ylabel("Konfigurasjon")
        ax1.set_xticklabels([f"Oppgave {i}" for i in task_range], rotation=0, ha='center')

        for label in ax1.get_yticklabels():
            label_text = label.get_text()
            if 'OpenAI' in label_text:
                label.set_color(model_colors['openai'])
                label.set_weight('bold')
            elif 'Mistral' in label_text or 'mistral' in label_text:
                label.set_color(model_colors['mistralai'])
                label.set_weight('bold')
            elif 'Moonshot' in label_text:
                label.set_color(model_colors['moonshotai'])
                label.set_weight('bold')

        ax2 = fig.add_subplot(gs[1, 0])
        intensity_data = []
        for stats in self.config_stats.values():
            chain_type = stats.chain_type
            model = stats.model
            total_events = sum(stats.progression_by_task.values())
            total_assessments = stats.function_progression.total

            if total_assessments > 0:
                intensity_data.append({
                    'chain_type': chain_type,
                    'model': model,
                    'total_events': total_events,
                    'total_assessments': total_assessments,
                    'pass_rate': stats.function_progression.pass_rate,
                })

        intensity_df = pd.DataFrame(intensity_data)
        intensity_df['config_short'] = intensity_df.apply(
            lambda row: format_config_label(row['chain_type'], row['model']), axis=1
        )
        intensity_df['model_cat'] = pd.Categorical(intensity_df['model'],
                                                    categories=model_order, ordered=True)
        intensity_df['chain_type_cat'] = pd.Categorical(intensity_df['chain_type'],
                                                         categories=chain_order, ordered=True)
        intensity_df = intensity_df.sort_values(['model_cat', 'chain_type_cat'])

        custom_palette = {model: color for model, color in model_colors.items()
                          if model in intensity_df['model'].values}
        sns.barplot(data=intensity_df, x='config_short', y='total_events',
                    hue='model', palette=custom_palette, ax=ax2)
        ax2.set_title("Gjenbruk av tidligere funksjoner per konfigurasjon", fontsize=12, fontweight="bold")
        ax2.set_xlabel("Konfigurasjon")
        ax2.set_ylabel("Unike kall til tidligere funksjoner")
        ax2.set_xticklabels(intensity_df['chain_type'].map(self.get_chain_display_name),
                            rotation=45, ha='right')

        handles, labels = ax2.get_legend_handles_labels()
        ax2.legend(handles, [self.get_legend_model_name(label) for label in labels],
                   title="Modell", loc='lower left', fontsize=9, framealpha=0.9)

        for p in ax2.patches:
            if p.get_height() > 0:
                ax2.annotate(f"{int(p.get_height())}",
                             (p.get_x() + p.get_width() / 2., p.get_height()),
                             ha='center', va='bottom', fontsize=8)

        ax3 = fig.add_subplot(gs[1, 1])
        sns.barplot(data=intensity_df, x='config_short', y='pass_rate',
                    hue='model', palette=custom_palette, ax=ax3)
        ax3.set_title("Andel eksamener med minst én gjenbrukt funksjon", fontsize=12, fontweight="bold")
        ax3.set_xlabel("Konfigurasjon")
        ax3.set_ylabel("Andel (%)")
        ax3.set_ylim(0, 100)
        ax3.set_xticklabels(intensity_df['chain_type'].map(self.get_chain_display_name),
                            rotation=45, ha='right')

        handles, labels = ax3.get_legend_handles_labels()
        ax3.legend(handles, [self.get_legend_model_name(label) for label in labels],
                   title="Modell", loc='lower left', fontsize=9, framealpha=0.9)

        for p in ax3.patches:
            if p.get_height() > 0:
                ax3.annotate(f"{p.get_height():.0f}%",
                             (p.get_x() + p.get_width() / 2., p.get_height()),
                             ha='center', va='bottom', fontsize=8)

        plt.suptitle("Analyse of funksjonsprogresjon", fontsize=16, fontweight="bold", y=0.98)
        plt.tight_layout()

        progression_path = output_dir / "progression_analysis.png"
        plt.savefig(progression_path, dpi=150)
        plt.close()

        print(f"Saved progression analysis: {progression_path}")

    def plot_progression_variance(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        model_colors = self.get_model_colors()

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]

        fig = plt.figure(figsize=(20, 14))
        gs = fig.add_gridspec(3, 2, hspace=0.35, wspace=0.3,
                              left=0.08, right=0.95, top=0.93, bottom=0.06)

        progression_matrix = {}
        tasks_by_exam = {}
        binary_progression_matrix = {}

        for stats in self.config_stats.values():
            chain_type = stats.chain_type
            model = stats.model
            config_label = f"{chain_type}|{model}"
            progression_matrix[config_label] = stats.progression_by_task.copy()
            tasks_by_exam[config_label] = [exam.total_tasks for exam in stats.exam_progression_info]

            binary_counts: dict[int, int] = {}
            for exam_info in stats.exam_progression_info:
                for task_num, count in exam_info.progression_events_by_task.items():
                    if count > 0:
                        binary_counts[task_num] = binary_counts.get(task_num, 0) + 1
            binary_progression_matrix[config_label] = binary_counts

        all_tasks: set[int] = set()
        for task_dict in progression_matrix.values():
            all_tasks.update(task_dict.keys())
        for task_list in tasks_by_exam.values():
            all_tasks.update(task_list)
        max_task = max(all_tasks) if all_tasks else 10
        task_range = range(1, max_task + 1)

        def format_config_label(chain_type: str, model: str) -> str:
            chain_display = self.get_chain_display_name(chain_type)
            model_display = self.get_short_model_name(model)
            return f"{model_display} ({chain_display})"

        percentage_data = []
        for config_label in progression_matrix:
            chain_type, model = config_label.split('|')
            tasks_exams = tasks_by_exam.get(config_label, [])
            binary_counts = binary_progression_matrix.get(config_label, {})

            for task_num in task_range:
                exam_count = sum(1 for tasks in tasks_exams if tasks >= task_num)
                progression_count = binary_counts.get(task_num, 0)
                percentage = (progression_count / exam_count * 100) if exam_count > 0 else 0
                percentage_data.append({
                    'config_label': config_label,
                    'chain_type': chain_type,
                    'model': model,
                    'task_number': task_num,
                    'progression_percentage': percentage,
                })

        percentage_df = pd.DataFrame(percentage_data)
        percentage_df['model_cat'] = pd.Categorical(percentage_df['model'],
                                                     categories=model_order, ordered=True)
        percentage_df['chain_type_cat'] = pd.Categorical(percentage_df['chain_type'],
                                                          categories=chain_order, ordered=True)
        percentage_df = percentage_df.sort_values(['model_cat', 'chain_type_cat'])
        percentage_df['task_number'] = percentage_df['task_number'].astype(int)
        percentage_df['config_short'] = percentage_df.apply(
            lambda row: format_config_label(row['chain_type'], row['model']), axis=1
        )

        ax1 = fig.add_subplot(gs[0, :])
        percentage_pivot = percentage_df.pivot(index='config_short', columns='task_number',
                                               values='progression_percentage')

        ordered_labels = [
            format_config_label(chain, model)
            for model in model_order
            for chain in chain_order
        ]
        percentage_pivot = percentage_pivot.reindex(
            [l for l in ordered_labels if l in percentage_pivot.index]
        )

        sns.heatmap(percentage_pivot, annot=True, cmap='YlOrRd', fmt='.1f',
                    linewidths=0.5, ax=ax1,
                    cbar_kws={"shrink": 0.6, "label": "Progresjonsandel (%)",
                              "location": "right", "pad": 0.02},
                    vmin=0, vmax=100)

        fig.text(0.5, 0.95, "Progresjonsannsynlighet per oppgaveposisjon",
                 ha='center', va='top', fontsize=14, fontweight='bold')

        ax1.set_xlabel("Oppgavenummer")
        ax1.set_ylabel("Konfigurasjon")
        ax1.set_xticklabels([f"Oppgave {i}" for i in task_range], rotation=0, ha='center')

        for label in ax1.get_yticklabels():
            label_text = label.get_text()
            if 'OpenAI' in label_text:
                label.set_color(model_colors['openai'])
                label.set_weight('bold')
            elif 'Mistral' in label_text or 'mistral' in label_text:
                label.set_color(model_colors['mistralai'])
                label.set_weight('bold')
            elif 'Moonshot' in label_text:
                label.set_color(model_colors['moonshotai'])
                label.set_weight('bold')

        ax2 = fig.add_subplot(gs[1, 0])
        intensity_data = []
        for stats in self.config_stats.values():
            chain_type = stats.chain_type
            model = stats.model
            config_label = format_config_label(chain_type, model)

            for exam_info in stats.exam_progression_info:
                for task_num in range(2, exam_info.total_tasks + 1):
                    event_count = exam_info.progression_events_by_task.get(task_num, 0)
                    intensity_data.append({
                        'config_label': config_label,
                        'model': model,
                        'chain_type': chain_type,
                        'task_number': task_num,
                        'event_count': event_count,
                    })

        if intensity_data:
            intensity_df = pd.DataFrame(intensity_data)
            intensity_df['task_number'] = intensity_df['task_number'].astype(int)
            intensity_df['model_cat'] = pd.Categorical(intensity_df['model'],
                                                        categories=model_order, ordered=True)
            intensity_df['chain_type_cat'] = pd.Categorical(intensity_df['chain_type'],
                                                             categories=chain_order, ordered=True)
            intensity_df = intensity_df.sort_values(['model_cat', 'chain_type_cat'])

            intensity_pivot = intensity_df.pivot_table(
                values='event_count', index='config_label',
                columns='task_number', aggfunc='mean'
            )
            intensity_pivot = intensity_pivot.reindex(
                [l for l in ordered_labels if l in intensity_pivot.index]
            )

            sns.heatmap(intensity_pivot, annot=True, cmap='YlOrRd', fmt='.2f',
                        linewidths=0.5, ax=ax2,
                        cbar_kws={"shrink": 0.8, "label": "Gjennomsnittlig antall unike kalte funksjoner"})

            for label in ax2.get_yticklabels():
                label_text = label.get_text()
                if 'OpenAI' in label_text:
                    label.set_color(model_colors['openai'])
                    label.set_weight('bold')
                elif 'Mistral' in label_text:
                    label.set_color(model_colors['mistralai'])
                    label.set_weight('bold')
                elif 'Moonshot' in label_text:
                    label.set_color(model_colors['moonshotai'])
                    label.set_weight('bold')

            ax2.set_title("Gjennomsnittlig antall unike tidligere funksjoner kalt per eksamen", fontsize=11, fontweight="bold")
            ax2.set_xlabel("Oppgavenummer")
            ax2.set_ylabel("Konfigurasjon")
            ax2.set_xticklabels([f"{int(c)}" for c in intensity_pivot.columns], rotation=0)
        else:
            ax2.text(0.5, 0.5, "Ingen data tilgjengelig", ha='center', va='center')
            ax2.set_title("Gjennomsnittlig antall unike tidligere funksjoner kalt per eksamen", fontsize=11, fontweight="bold")

        ax3 = fig.add_subplot(gs[1, 1])
        variance_data = []
        for stats in self.config_stats.values():
            chain_type = stats.chain_type
            model = stats.model
            for exam in stats.exam_progression_info:
                variance_data.append({
                    'chain_type': chain_type,
                    'model': model,
                    'total_progression_events': exam.total_progression_events,
                })

        if variance_data:
            variance_df = pd.DataFrame(variance_data)
            variance_df['model_cat'] = pd.Categorical(variance_df['model'],
                                                       categories=model_order, ordered=True)
            variance_df['chain_type_cat'] = pd.Categorical(variance_df['chain_type'],
                                                            categories=chain_order, ordered=True)
            variance_df = variance_df.sort_values(['model_cat', 'chain_type_cat'])

            custom_palette = {m: c for m, c in model_colors.items()
                              if m in variance_df['model'].values}

            sns.violinplot(data=variance_df, x='chain_type', y='total_progression_events',
                           hue='model', palette=custom_palette, ax=ax3,
                           inner=None, cut=0, dodge=True,
                           bw_adjust=0.7, linewidth=1, alpha=0.5)
            sns.stripplot(data=variance_df, x='chain_type', y='total_progression_events',
                          hue='model', palette=custom_palette, ax=ax3,
                          dodge=True, jitter=0.08, alpha=0.85, size=4, linewidth=0.3,
                          edgecolor='gray')

            ax3.set_title("Progresjonshendelser per eksamen", fontsize=12, fontweight="bold")
            ax3.set_xlabel("Konfigurasjon", fontsize=12)
            ax3.set_ylabel("Unike kall til tidligere funksjoner")
            ax3.set_xticks(range(len(chain_order)))
            ax3.set_xticklabels(
                [self.get_chain_display_name(c) for c in chain_order]
            )
            ax3.yaxis.set_major_locator(plt.MaxNLocator(integer=True))

            handles, labels = ax3.get_legend_handles_labels()
            n = len(custom_palette)
            ax3.legend(handles[:n], [self.get_legend_model_name(l) for l in labels[:n]],
                       title="Modell", loc='upper left', bbox_to_anchor=(1.01, 1),
                       fontsize=9, framealpha=0.9)
        else:
            ax3.text(0.5, 0.5, "Ingen data tilgjengelig", ha='center', va='center')
            ax3.set_title("Progresjonshendelser per eksamen", fontsize=12, fontweight="bold")

        ax4 = fig.add_subplot(gs[2, :])
        rate_data = []
        for stats in self.config_stats.values():
            chain_type = stats.chain_type
            model = stats.model
            for exam_info in stats.exam_progression_info:
                eligible_tasks = exam_info.total_tasks - 1
                if eligible_tasks > 0:
                    rate = exam_info.total_progression_events / eligible_tasks
                    rate_data.append({
                        'chain_type': chain_type,
                        'model': model,
                        'progression_rate': rate,
                    })

        if rate_data:
            rate_df = pd.DataFrame(rate_data)
            rate_df['model_cat'] = pd.Categorical(rate_df['model'],
                                                   categories=model_order, ordered=True)
            rate_df['chain_type_cat'] = pd.Categorical(rate_df['chain_type'],
                                                        categories=chain_order, ordered=True)
            rate_df = rate_df.sort_values(['model_cat', 'chain_type_cat'])

            custom_palette4 = {m: c for m, c in model_colors.items()
                                if m in rate_df['model'].values}

            sns.violinplot(data=rate_df, x='chain_type', y='progression_rate',
                           hue='model', palette=custom_palette4, ax=ax4,
                           inner=None, cut=0, dodge=True,
                           bw_adjust=0.7, linewidth=1, alpha=0.5)
            sns.stripplot(data=rate_df, x='chain_type', y='progression_rate',
                          hue='model', palette=custom_palette4, ax=ax4,
                          dodge=True, jitter=0.08, alpha=0.85, size=4, linewidth=0.3,
                          edgecolor='gray')

            ax4.set_title("Normalisert progresjonsrate per eksamen\n(Unike kall til tidligere funksjoner / oppgaver med gjenbruksmulighet)",
                          fontsize=12, fontweight="bold")
            ax4.set_xlabel("Konfigurasjon", fontsize=12)
            ax4.set_ylabel("Progresjonsrate (gjenbruk per mulig oppgave)")
            ax4.set_xticks(range(len(chain_order)))
            ax4.set_xticklabels(
                [self.get_chain_display_name(c) for c in chain_order]
            )
            ax4.grid(True, alpha=0.3, axis='y')

            handles, labels = ax4.get_legend_handles_labels()
            n = len(custom_palette4)
            ax4.legend(handles[:n], [self.get_legend_model_name(l) for l in labels[:n]],
                       title="Modell", loc='upper left', bbox_to_anchor=(1.01, 1),
                       fontsize=9, framealpha=0.9)
        else:
            ax4.text(0.5, 0.5, "Ingen data tilgjengelig", ha='center', va='center')
            ax4.set_title("Normalisert progresjonsrate per eksamen", fontsize=12, fontweight="bold")

        plt.suptitle("Funksjonsprogresjonsanalyse", fontsize=16, fontweight="bold", y=0.99)
        plt.savefig(output_dir / "progression_variance.png", dpi=150, bbox_inches="tight")
        plt.close()

        print(f"Saved progression variance analysis: {output_dir / 'progression_variance.png'}")

    def plot_combined_progression_with_variance(self, output_dir: Path) -> None:
        """Mirror of progression_variance but using actual + missed events combined."""
        output_dir.mkdir(parents=True, exist_ok=True)

        has_missed = any(
            exam.total_missed_events > 0
            for stats in self.config_stats.values()
            for exam in stats.exam_progression_info
        )
        if not has_missed:
            print("No missed opportunity data. Skipping combined progression figure.")
            return

        model_colors = self.get_model_colors()
        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]

        def fmt_label(chain_type: str, model: str) -> str:
            chain_display = self.get_chain_display_name(chain_type)
            return f"{self.get_short_model_name(model)} ({chain_display})"

        ordered_labels = [
            fmt_label(chain, model)
            for model in model_order
            for chain in chain_order
        ]

        all_task_nums: set[int] = set()
        for stats in self.config_stats.values():
            for exam in stats.exam_progression_info:
                all_task_nums.update(range(2, exam.total_tasks + 1))
        if not all_task_nums:
            return
        task_range = range(2, max(all_task_nums) + 1)

        fig = plt.figure(figsize=(20, 14))
        gs = fig.add_gridspec(3, 2, hspace=0.35, wspace=0.3,
                              left=0.08, right=0.95, top=0.93, bottom=0.06)

        intensity_data: list[dict] = []
        for stats in self.config_stats.values():
            label = fmt_label(stats.chain_type, stats.model)
            for exam in stats.exam_progression_info:
                for task_num in range(2, exam.total_tasks + 1):
                    combined = (
                        exam.progression_events_by_task.get(task_num, 0)
                        + exam.missed_events_by_task.get(task_num, 0)
                    )
                    intensity_data.append({
                        'label': label,
                        'chain_type': stats.chain_type,
                        'model': stats.model,
                        'task_number': task_num,
                        'event_count': combined,
                    })

        pct_rows: list[dict] = []
        for stats in self.config_stats.values():
            label = fmt_label(stats.chain_type, stats.model)
            for task_num in task_range:
                eligible = sum(1 for e in stats.exam_progression_info if e.total_tasks >= task_num)
                if eligible == 0:
                    continue
                has_any = sum(
                    1 for e in stats.exam_progression_info
                    if e.total_tasks >= task_num
                    and (
                        e.progression_events_by_task.get(task_num, 0)
                        + e.missed_events_by_task.get(task_num, 0)
                    ) > 0
                )
                pct_rows.append({'label': label, 'task_number': task_num,
                                 'pct': (has_any / eligible) * 100})

        pct_df = pd.DataFrame(pct_rows)
        pct_pivot = pct_df.pivot(index='label', columns='task_number', values='pct')
        pct_pivot = pct_pivot.reindex([l for l in ordered_labels if l in pct_pivot.index])

        ax1 = fig.add_subplot(gs[0, :])
        sns.heatmap(pct_pivot, annot=True, cmap='YlOrRd', fmt='.1f',
                    ax=ax1, vmin=0, vmax=100,
                    cbar_kws={"shrink": 0.6, "label": "Progresjonsandel (%)",
                              "location": "right", "pad": 0.02},
                    linewidths=0.5, linecolor='white')
        ax1.set_title("Progresjonsannsynlighet per oppgaveposisjon",
                      fontsize=12, fontweight='bold')
        ax1.set_xlabel("Oppgavenummer")
        ax1.set_ylabel("Konfigurasjon")
        ax1.set_xticklabels([f"Oppgave {int(c)}" for c in pct_pivot.columns], rotation=0, ha='center')
        ax1.tick_params(axis='y', rotation=0)

        intensity_df = pd.DataFrame(intensity_data)
        intensity_pivot = intensity_df.pivot_table(
            values='event_count', index='label', columns='task_number', aggfunc='mean'
        )
        intensity_pivot = intensity_pivot.reindex(
            [l for l in ordered_labels if l in intensity_pivot.index]
        )

        ax2 = fig.add_subplot(gs[1, 0])
        sns.heatmap(intensity_pivot, annot=True, cmap='Blues', fmt='.2f',
                    ax=ax2,
                    cbar_kws={"shrink": 0.7, "label": "Gjennomsnittlig antall unike kalte funksjoner"},
                    linewidths=0.4, linecolor='white')
        ax2.set_title("Gjennomsnittlig antall unike tidligere funksjoner kalt per eksamen",
                      fontsize=11, fontweight='bold')
        ax2.set_xlabel("Oppgavenummer")
        ax2.set_ylabel("Konfigurasjon")
        ax2.tick_params(axis='y', rotation=0)

        ax3 = fig.add_subplot(gs[1, 1])
        combined_violin: list[dict] = []
        for stats in self.config_stats.values():
            for exam in stats.exam_progression_info:
                combined_total = exam.total_progression_events + exam.total_missed_events
                combined_violin.append({
                    'chain_type': stats.chain_type,
                    'model': stats.model,
                    'combined_total': combined_total,
                })

        if combined_violin:
            vdf = pd.DataFrame(combined_violin)
            vdf['model_cat'] = pd.Categorical(vdf['model'], categories=model_order, ordered=True)
            vdf['chain_type_cat'] = pd.Categorical(vdf['chain_type'], categories=chain_order, ordered=True)
            vdf = vdf.sort_values(['model_cat', 'chain_type_cat'])
            palette3 = {m: c for m, c in model_colors.items() if m in vdf['model'].values}

            sns.violinplot(data=vdf, x='chain_type', y='combined_total',
                           hue='model', palette=palette3, ax=ax3,
                           inner=None, cut=0, dodge=True, bw_adjust=0.7, linewidth=1, alpha=0.5)
            sns.stripplot(data=vdf, x='chain_type', y='combined_total',
                          hue='model', palette=palette3, ax=ax3,
                          dodge=True, jitter=0.08, alpha=0.85, size=4, linewidth=0.3,
                          edgecolor='gray')

            ax3.set_title("Progresjonshendelser per eksamen",
                          fontsize=11, fontweight='bold')
            ax3.set_xlabel("Konfigurasjon", fontsize=12)
            ax3.set_ylabel("Unike kall til tidligere funksjoner")
            ax3.set_xticks(range(len(chain_order)))
            ax3.set_xticklabels(
                [self.get_chain_display_name(c) for c in chain_order],
                rotation=45, ha='right'
            )
            ax3.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
            handles, labels_leg = ax3.get_legend_handles_labels()
            n = len(palette3)
            ax3.legend(handles[:n], [self.get_legend_model_name(l) for l in labels_leg[:n]],
                       title="Modell", loc='upper left', bbox_to_anchor=(1.01, 1),
                       fontsize=9, framealpha=0.9)

        ax4 = fig.add_subplot(gs[2, :])
        rate_data: list[dict] = []
        for stats in self.config_stats.values():
            for exam in stats.exam_progression_info:
                eligible_tasks = exam.total_tasks - 1
                if eligible_tasks > 0:
                    combined_total = exam.total_progression_events + exam.total_missed_events
                    rate_data.append({
                        'chain_type': stats.chain_type,
                        'model': stats.model,
                        'rate': combined_total / eligible_tasks,
                    })

        if rate_data:
            rdf = pd.DataFrame(rate_data)
            rdf['model_cat'] = pd.Categorical(rdf['model'], categories=model_order, ordered=True)
            rdf['chain_type_cat'] = pd.Categorical(rdf['chain_type'], categories=chain_order, ordered=True)
            rdf = rdf.sort_values(['model_cat', 'chain_type_cat'])
            palette4 = {m: c for m, c in model_colors.items() if m in rdf['model'].values}

            sns.violinplot(data=rdf, x='chain_type', y='rate',
                           hue='model', palette=palette4, ax=ax4,
                           inner=None, cut=0, dodge=True, bw_adjust=0.7, linewidth=1, alpha=0.5)
            sns.stripplot(data=rdf, x='chain_type', y='rate',
                          hue='model', palette=palette4, ax=ax4,
                          dodge=True, jitter=0.08, alpha=0.85, size=4, linewidth=0.3,
                          edgecolor='gray')

            ax4.set_title(
                "Normalisert progresjonsrate per eksamen\n"
                "(Unike kall til tidligere funksjoner / oppgaver med gjenbruksmulighet)",
                fontsize=12, fontweight='bold')
            ax4.set_xlabel("Konfigurasjon", fontsize=12)
            ax4.set_ylabel("Progresjonsrate (gjenbruk per mulig oppgave)")
            ax4.set_xticks(range(len(chain_order)))
            ax4.set_xticklabels(
                [self.get_chain_display_name(c) for c in chain_order]
            )
            ax4.grid(True, alpha=0.3, axis='y')
            handles, labels_leg = ax4.get_legend_handles_labels()
            n = len(palette4)
            ax4.legend(handles[:n], [self.get_legend_model_name(l) for l in labels_leg[:n]],
                       title="Modell", loc='upper left', bbox_to_anchor=(1.01, 1),
                       fontsize=9, framealpha=0.9)

        plt.suptitle("Kombinert funksjonsprogresjonsanalyse",
                     fontsize=16, fontweight='bold', y=0.99)
        plt.savefig(output_dir / "combined_progression_variance.png", dpi=150, bbox_inches='tight')
        plt.close()
        print(f"Saved combined progression figure: {output_dir / 'combined_progression_variance.png'}")

    def plot_missed_opportunity_heatmap(self, output_dir: Path) -> None:
        """Side-by-side heatmaps: actual reuse rate vs missed opportunity rate per task position."""
        output_dir.mkdir(parents=True, exist_ok=True)

        model_colors = self.get_model_colors()

        has_potential = any(
            bool(stats.potential_missed_by_task)
            for stats in self.config_stats.values()
        )
        if not has_potential:
            print("No potential progression data available. Skipping missed opportunity heatmap.")
            return

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]

        def format_label(chain_type: str, model: str) -> str:
            chain_display = self.get_chain_display_name(chain_type)
            return f"{self.get_short_model_name(model)} ({chain_display})"

        ordered_labels = [
            format_label(chain, model)
            for model in model_order
            for chain in chain_order
        ]

        all_task_nums: set[int] = set()
        for stats in self.config_stats.values():
            for exam in stats.exam_progression_info:
                all_task_nums.update(range(2, exam.total_tasks + 1))
            all_task_nums.update(stats.potential_missed_by_task.keys())
        if not all_task_nums:
            return
        task_range = range(2, max(all_task_nums) + 1)

        actual_rows: list[dict] = []
        missed_rows: list[dict] = []

        for stats in self.config_stats.values():
            label = format_label(stats.chain_type, stats.model)
            n_exams = len(stats.exam_progression_info)
            if n_exams == 0:
                continue

            actual_by_task: dict[int, int] = {}
            for exam in stats.exam_progression_info:
                for task_num, count in exam.progression_events_by_task.items():
                    if count > 0:
                        actual_by_task[task_num] = actual_by_task.get(task_num, 0) + 1

            for task_num in task_range:
                eligible = sum(
                    1 for exam in stats.exam_progression_info
                    if exam.total_tasks >= task_num
                )
                if eligible == 0:
                    continue
                actual_rows.append({
                    'label': label,
                    'task_number': task_num,
                    'pct': (actual_by_task.get(task_num, 0) / eligible) * 100,
                })
                missed_rows.append({
                    'label': label,
                    'task_number': task_num,
                    'pct': (stats.potential_missed_by_task.get(task_num, 0) / eligible) * 100,
                })

        actual_df = pd.DataFrame(actual_rows)
        missed_df = pd.DataFrame(missed_rows)

        actual_pivot = actual_df.pivot(index='label', columns='task_number', values='pct')
        missed_pivot = missed_df.pivot(index='label', columns='task_number', values='pct')

        actual_pivot = actual_pivot.reindex([l for l in ordered_labels if l in actual_pivot.index])
        missed_pivot = missed_pivot.reindex([l for l in ordered_labels if l in missed_pivot.index])

        vmax = max(
            actual_pivot.values[~pd.isna(actual_pivot.values)].max() if actual_pivot.size else 0,
            missed_pivot.values[~pd.isna(missed_pivot.values)].max() if missed_pivot.size else 0,
        )

        _fig, (ax_actual, ax_missed) = plt.subplots(1, 2, figsize=(18, 6))

        sns.heatmap(
            actual_pivot, annot=True, fmt='.0f', cmap='YlGn',
            vmin=0, vmax=vmax, ax=ax_actual,
            cbar_kws={"shrink": 0.7, "label": "% av eksamener"},
            linewidths=0.4, linecolor='white',
        )
        ax_actual.set_title("Faktisk gjenbruksrate per oppgaveposisjon\n(% av eksamener der oppgave N kalte en tidligere funksjon)",
                            fontsize=11, fontweight='bold')
        ax_actual.set_xlabel("Oppgavenummer")
        ax_actual.set_ylabel("")
        ax_actual.tick_params(axis='y', rotation=0)
        for label in ax_actual.get_yticklabels():
            label_text = label.get_text()
            if 'OpenAI' in label_text:
                label.set_color(model_colors['openai'])
                label.set_weight('bold')
            elif 'Mistral' in label_text:
                label.set_color(model_colors['mistralai'])
                label.set_weight('bold')
            elif 'Moonshot' in label_text:
                label.set_color(model_colors['moonshotai'])
                label.set_weight('bold')

        sns.heatmap(
            missed_pivot, annot=True, fmt='.0f', cmap='YlOrRd',
            vmin=0, vmax=vmax, ax=ax_missed,
            cbar_kws={"shrink": 0.7, "label": "% av eksamener"},
            linewidths=0.4, linecolor='white',
        )
        ax_missed.set_title("Tapte gjenbruksmuligheter per oppgaveposisjon\n(% av eksamener der oppgave N kunne ha kalt en tidligere funksjon, men ikke gjorde det)",
                            fontsize=11, fontweight='bold')
        ax_missed.set_xlabel("Oppgavenummer")
        ax_missed.set_ylabel("")
        ax_missed.tick_params(axis='y', rotation=0)
        for label in ax_missed.get_yticklabels():
            label_text = label.get_text()
            if 'OpenAI' in label_text:
                label.set_color(model_colors['openai'])
                label.set_weight('bold')
            elif 'Mistral' in label_text:
                label.set_color(model_colors['mistralai'])
                label.set_weight('bold')
            elif 'Moonshot' in label_text:
                label.set_color(model_colors['moonshotai'])
                label.set_weight('bold')

        plt.suptitle("Faktisk og tapte gjenbruksmuligheter per oppgaveposisjon",
                     fontsize=14, fontweight='bold', y=1.02)
        plt.tight_layout()
        out_path = output_dir / "missed_opportunity_heatmap.png"
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
        print(f"Saved missed opportunity heatmap: {out_path}")

    def plot_progression_comparison(self, output_dir: Path) -> None:
        """Grouped bar chart: actual reuse rate vs missed opportunity rate per config.
        Both rates share the same denominator: eligible task slots (tasks 2+)."""
        output_dir.mkdir(parents=True, exist_ok=True)

        has_potential = any(
            bool(stats.potential_missed_by_task)
            for stats in self.config_stats.values()
        )
        if not has_potential:
            print("No potential progression data available. Skipping comparison plot.")
            return

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]
        model_colors = self.get_model_colors()

        rows = []
        for stats in self.config_stats.values():
            total_eligible = sum(
                max(exam.total_tasks - 1, 0) for exam in stats.exam_progression_info
            )
            if total_eligible == 0:
                continue
            total_actual = sum(exam.total_progression_events for exam in stats.exam_progression_info)
            total_missed = sum(exam.total_missed_events for exam in stats.exam_progression_info)
            rows.append({
                "chain_type": stats.chain_type,
                "model": stats.model,
                "actual_rate": total_actual / total_eligible,
                "potential_rate": total_missed / total_eligible,
            })

        if not rows:
            print("No data for progression comparison. Skipping.")
            return

        plot_df = pd.DataFrame(rows)
        plot_df["model_cat"] = pd.Categorical(plot_df["model"], categories=model_order, ordered=True)
        plot_df["chain_type_cat"] = pd.Categorical(plot_df["chain_type"], categories=chain_order, ordered=True)
        plot_df = plot_df.sort_values(["model_cat", "chain_type_cat"])

        x = range(len(plot_df))
        bar_width = 0.35
        offsets = [-bar_width / 2, bar_width / 2]

        max_val = max(plot_df["actual_rate"].max(), plot_df["potential_rate"].max())

        _fig, ax = plt.subplots(figsize=(16, 7))

        actual_bars = ax.bar(
            [xi + offsets[0] for xi in x],
            plot_df["actual_rate"],
            width=bar_width,
            color=[model_colors.get(m, "#7f7f7f") for m in plot_df["model"]],
            alpha=0.9,
        )
        potential_bars = ax.bar(
            [xi + offsets[1] for xi in x],
            plot_df["potential_rate"],
            width=bar_width,
            color=[model_colors.get(m, "#7f7f7f") for m in plot_df["model"]],
            alpha=0.45,
            hatch="//",
        )

        for bar in actual_bars:
            h = bar.get_height()
            if h > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, h + max_val * 0.02,
                        f"{h:.2f}", ha="center", va="bottom", fontsize=7)
        for bar in potential_bars:
            h = bar.get_height()
            if h > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, h + max_val * 0.02,
                        f"{h:.2f}", ha="center", va="bottom", fontsize=7)

        ax.set_xticks(list(x))
        ax.set_xticklabels(
            plot_df.apply(
                lambda row: f"{self.get_short_model_name(row['model'])}\n({self.get_chain_display_name(row['chain_type'])})",
                axis=1,
            ),
            fontsize=8,
        )
        ax.set_ylabel("Gjenbrukshendelser per oppgave")
        ax.set_ylim(0, max_val * 1.2)
        ax.set_title(
            "Faktisk gjenbruk vs tapte gjenbruksmuligheter\n"
            "(antall gjenbrukshendelser per oppgave)",
            fontsize=11, fontweight="bold",
        )
        ax.grid(axis="y", alpha=0.3)

        from matplotlib.patches import Patch
        model_patches = [
            Patch(facecolor=model_colors[m], label=self.get_legend_model_name(m))
            for m in model_order if m in plot_df["model"].values
        ]
        style_patches = [
            Patch(facecolor="gray", alpha=0.9, label="Faktisk gjenbruk"),
            Patch(facecolor="gray", alpha=0.45, hatch="//", label="Tapte gjenbruksmuligheter"),
        ]
        ax.legend(handles=model_patches + style_patches, fontsize=9,
                  loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0)

        plt.tight_layout()
        out_path = output_dir / "progression_comparison.png"
        plt.savefig(out_path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"Saved progression comparison: {out_path}")
