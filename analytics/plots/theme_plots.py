from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


class ThemePlotsMixin:
    def plot_themes_analysis(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        all_themes: defaultdict = defaultdict(int)
        all_theme_keywords: defaultdict = defaultdict(lambda: defaultdict(int))

        for stats in self.config_stats.values():
            for theme, count in stats.themes.items():
                all_themes[theme] += count
                for keyword, keyword_count in stats.theme_keywords.get(theme, {}).items():
                    all_theme_keywords[theme][keyword] += keyword_count

        if not all_themes:
            print("No themes found in data")
            return

        self.plot_config_theme_comparison(output_dir)
        self.plot_config_keywords_comparison(output_dir)
        self.plot_theme_overview(output_dir, all_themes, all_theme_keywords)

    def plot_config_theme_comparison(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]

        fig = plt.figure(figsize=(20, 14))
        gs = fig.add_gridspec(3, 3, hspace=0.4, wspace=0.3)

        theme_data_by_config = {}
        for stats in self.config_stats.values():
            config_label = f"{stats.chain_type}-{stats.model}"
            top_themes = sorted(stats.themes.items(), key=lambda x: x[1], reverse=True)[:10]
            if not top_themes:
                continue
            themes, counts = zip(*top_themes)
            theme_data_by_config[config_label] = {
                'themes': themes,
                'counts': counts,
                'chain_type': stats.chain_type,
                'model': stats.model,
            }

        for model_idx, model in enumerate(model_order):
            for chain_idx, chain_type in enumerate(chain_order):
                config_label = f"{chain_type}-{model}"
                ax = fig.add_subplot(gs[chain_idx, model_idx])

                if config_label in theme_data_by_config:
                    data = theme_data_by_config[config_label]
                    sns.barplot(x=list(data['counts']), y=list(data['themes']),
                                palette="viridis", ax=ax)
                    model_display = self.get_short_model_name(model)
                    ax.set_title(f"{model_display} / {self.get_chain_display_name(chain_type)}", fontsize=11, fontweight="bold")
                    ax.set_xlabel("Antall")
                    ax.set_ylabel("Tema")
                    ax.grid(axis='x', alpha=0.3)
                else:
                    model_display = self.get_short_model_name(model)
                    ax.set_title(f"{model_display} / {self.get_chain_display_name(chain_type)} - No Data", fontsize=11, fontweight="bold")
                    ax.text(0.5, 0.5, "No data available", ha='center', va='center',
                            transform=ax.transAxes, fontsize=10)
                    ax.set_xticks([])
                    ax.set_yticks([])

        plt.suptitle("Topp 10 temaer per konfigurasjon", fontsize=14, fontweight="bold")

        comparison_path = output_dir / "config_theme_comparison.png"
        plt.savefig(comparison_path, dpi=150, bbox_inches="tight")
        plt.close()

        print(f"Saved configuration comparison: {comparison_path}")

    def plot_config_keywords_comparison(self, output_dir: Path) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]

        fig = plt.figure(figsize=(20, 14))
        gs = fig.add_gridspec(3, 3, hspace=0.4, wspace=0.3)

        keyword_data_by_config = {}
        for stats in self.config_stats.values():
            config_label = f"{stats.chain_type}-{stats.model}"

            all_keywords: defaultdict = defaultdict(int)
            for theme_keywords in stats.theme_keywords.values():
                for keyword, count in theme_keywords.items():
                    all_keywords[keyword] += count

            top_keywords = sorted(all_keywords.items(), key=lambda x: x[1], reverse=True)[:10]
            if not top_keywords:
                continue
            keywords, counts = zip(*top_keywords)
            keyword_data_by_config[config_label] = {
                'keywords': keywords,
                'counts': counts,
                'chain_type': stats.chain_type,
                'model': stats.model,
            }

        for model_idx, model in enumerate(model_order):
            for chain_idx, chain_type in enumerate(chain_order):
                config_label = f"{chain_type}-{model}"
                ax = fig.add_subplot(gs[chain_idx, model_idx])

                if config_label in keyword_data_by_config:
                    data = keyword_data_by_config[config_label]
                    sns.barplot(x=list(data['counts']), y=list(data['keywords']),
                                palette="flare_r", ax=ax)
                    model_display = self.get_short_model_name(model)
                    ax.set_title(f"{model_display} / {self.get_chain_display_name(chain_type)}", fontsize=11, fontweight="bold")
                    ax.set_xlabel("Count")
                    ax.set_ylabel("Keyword")
                    ax.grid(axis='x', alpha=0.3)
                else:
                    model_display = self.get_short_model_name(model)
                    ax.set_title(f"{model_display} / {self.get_chain_display_name(chain_type)} - No Data", fontsize=11, fontweight="bold")
                    ax.text(0.5, 0.5, "No data available", ha='center', va='center',
                            transform=ax.transAxes, fontsize=10)
                    ax.set_xticks([])
                    ax.set_yticks([])

        plt.suptitle("Topp 10 nøkkelord per konfigurasjon", fontsize=14, fontweight="bold")

        comparison_path = output_dir / "config_keywords_comparison.png"
        plt.savefig(comparison_path, dpi=150, bbox_inches="tight")
        plt.close()

        print(f"Saved keywords configuration comparison: {comparison_path}")

    def plot_theme_overview(self, output_dir: Path, all_themes: defaultdict, all_theme_keywords: defaultdict) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)

        fig = plt.figure(figsize=(20, 14))
        gs = fig.add_gridspec(2, 2, hspace=0.4, wspace=0.3)

        # Top 15 Themes (Overall)
        ax1 = fig.add_subplot(gs[0, 0])
        top_themes = sorted(all_themes.items(), key=lambda x: x[1], reverse=True)[:15]
        themes, counts = zip(*top_themes)
        sns.barplot(x=list(counts), y=list(themes), palette="viridis", ax=ax1)
        ax1.set_title("Topp 15 temaer (totalt)", fontsize=12, fontweight="bold")
        ax1.set_xlabel("Frekvens")
        ax1.set_ylabel("Tema")
        ax1.grid(axis='x', alpha=0.3)

        # Top 15 Keywords (Overall)
        ax2 = fig.add_subplot(gs[0, 1])
        all_keywords_flat: defaultdict = defaultdict(int)
        for keyword_counts in all_theme_keywords.values():
            for keyword, count in keyword_counts.items():
                all_keywords_flat[keyword] += count
        top_keywords = sorted(all_keywords_flat.items(), key=lambda x: x[1], reverse=True)[:15]
        keywords, keyword_counts = zip(*top_keywords)
        sns.barplot(x=list(keyword_counts), y=list(keywords), palette="flare_r", ax=ax2)
        ax2.set_title("Topp 15 nøkkelord (totalt)", fontsize=12, fontweight="bold")
        ax2.set_xlabel("Frekvens")
        ax2.set_ylabel("Nøkkelord")
        ax2.grid(axis='x', alpha=0.3)

        # Unique Themes by Configuration
        ax3 = fig.add_subplot(gs[1, 0])
        unique_themes_data = []
        for stats in self.config_stats.values():
            unique_themes_data.append({
                'chain_type': stats.chain_type,
                'model': stats.model,
                'unique_count': len(stats.themes),
            })
        unique_themes_df = pd.DataFrame(unique_themes_data)

        chain_order = ["naive", "single-agent", "multi-agent"]
        model_order = ["openai", "mistralai", "moonshotai"]

        unique_themes_pivot = unique_themes_df.pivot(index='chain_type', columns='model', values='unique_count')
        unique_themes_pivot = unique_themes_pivot.reindex(index=chain_order, columns=model_order)
        unique_themes_pivot.columns = [self.get_short_model_name(m) for m in unique_themes_pivot.columns]

        sns.heatmap(unique_themes_pivot, annot=True, fmt='g', cmap='YlOrRd',
                    linewidths=0.5, ax=ax3, cbar_kws={"shrink": 0.8})
        ax3.set_title("Unike temaer per konfigurasjon", fontsize=12, fontweight="bold")
        ax3.set_xlabel("Modell")
        ax3.set_ylabel("Konfigurasjon")

        # Unique Keywords by Configuration
        ax4 = fig.add_subplot(gs[1, 1])
        unique_keywords_data = []
        for stats in self.config_stats.values():
            unique_keywords = set()
            for theme_keywords in stats.theme_keywords.values():
                unique_keywords.update(theme_keywords.keys())
            unique_keywords_data.append({
                'chain_type': stats.chain_type,
                'model': stats.model,
                'unique_count': len(unique_keywords),
            })
        unique_keywords_df = pd.DataFrame(unique_keywords_data)

        unique_keywords_pivot = unique_keywords_df.pivot(index='chain_type', columns='model', values='unique_count')
        unique_keywords_pivot = unique_keywords_pivot.reindex(index=chain_order, columns=model_order)
        unique_keywords_pivot.columns = [self.get_short_model_name(m) for m in unique_keywords_pivot.columns]

        sns.heatmap(unique_keywords_pivot, annot=True, fmt='g', cmap='Blues',
                    linewidths=0.5, ax=ax4, cbar_kws={"shrink": 0.8})
        ax4.set_title("Unike nøkkelord per konfigurasjon", fontsize=12, fontweight="bold")
        ax4.set_xlabel("Modell")
        ax4.set_ylabel("Konfigurasjon")

        plt.suptitle("Oversikt over temaer og nøkkelord", fontsize=16, fontweight="bold")

        overview_path = output_dir / "themes_overview.png"
        plt.savefig(overview_path, dpi=150, bbox_inches="tight")
        plt.close()

        print(f"Saved themes overview: {overview_path}")
