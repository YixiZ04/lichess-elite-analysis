import pandas as pd
import numpy as np

import os
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, PercentFormatter, StrMethodFormatter
import matplotlib.dates as mdates
from matplotlib.patches import Patch, Rectangle

from calendar import month_abbr

import seaborn as sns

# Functions

def obtain_total_games_df(path2tsv):
    total_games_df = pd.read_csv(path2tsv, sep="\t")
    total_games_df = total_games_df[["Month", "Games"]]

    date_list = total_games_df.loc[:, "Month"].to_list()
    total_games_df["Year"] = np.int16([date_.split("-")[0].strip() for date_ in date_list])
    total_games_df = total_games_df.drop("Month", axis=1)
    total_games_df = total_games_df.set_index("Year")

    total_games_df["Games"] = np.int64(["".join(game.split(",")) for game in total_games_df.loc[:, "Games"].tolist()])

    return total_games_df.groupby("Year").sum().drop(2026, axis=0)


def plot_lichess_games_per_year(result_df: pd.DataFrame,
                                total_games_per_year_df: pd.DataFrame,
                                path2save_fig: str):


# Combine both DataFrames, aligning by Year
    plot_df = pd.concat(
        [
            result_df["game_count"].rename("Elite"),
            total_games_per_year_df["Games"].rename("Total")
        ],
        axis=1
    ).sort_index()

    # Calculate relative percentage
    plot_df["Percentage"] = (
        plot_df["Elite"] / plot_df["Total"].where(plot_df["Total"] > 0)
    ) * 100

    # Colors
    LIGHT_BLUE = "#56B4E9"
    VIOLET = "#9467BD"
    LIGHT_GREEN = "#76C893"

    fig, ax = plt.subplots(figsize=(15, 8))
    ax2 = ax.twinx()

    # ---------------------------------
    # Primary axis: Total and Elite games
    # ---------------------------------

    for column, label, color in [
        ("Total", "Total games", LIGHT_BLUE),
        ("Elite", "Elite games", VIOLET)
    ]:
        ax.plot(
            plot_df.index,
            plot_df[column],
            label=label,
            color=color,
            marker="o",
            markersize=9,
            linestyle="--",
            linewidth=2,
            markeredgecolor="white",
            markeredgewidth=1.5
        )

        for year, count in plot_df[column].dropna().items():
            ax.annotate(
                f"{count:,.0f}",
                xy=(year, count),
                xytext=(0, -12 if column == "Elite" else 12),
                textcoords="offset points",
                ha="center",
                va="top" if column == "Elite" else "bottom",
                fontsize=9,
                fontweight="medium",
                color=color
            )

    # ---------------------------------
    # Secondary axis: Elite percentage
    # ---------------------------------

    ax2.plot(
        plot_df.index,
        plot_df["Percentage"],
        label="Elite games (%)",
        color=LIGHT_GREEN,
        marker="D",
        markersize=8,
        linestyle="--",
        linewidth=2,
        markeredgecolor="white",
        markeredgewidth=1.5
    )

    # ---------------------------------
    # Axis formatting
    # ---------------------------------

    ax.set_yscale("log")

    def format_number(x, pos=None):
        if x >= 1e9:
            return f"{x / 1e9:g}B"
        elif x >= 1e6:
            return f"{x / 1e6:g}M"
        elif x >= 1e3:
            return f"{x / 1e3:g}K"
        return f"{x:g}"

    ax.yaxis.set_major_formatter(FuncFormatter(format_number))

    ax2.yaxis.set_major_formatter(
        PercentFormatter(xmax=100, decimals=2)
    )

    ax.set_xticks(plot_df.index)

    ax.set_xlabel("Year", fontsize=12)
    ax.set_ylabel("Games played (log scale)", fontsize=12)

    ax2.set_ylabel(
        "% Elite Games / Total Games",
        fontsize=12,
        color="#38965B",
        labelpad=12
    )

    ax2.tick_params(axis="y", colors="#38965B")
    ax2.spines["right"].set_color(LIGHT_GREEN)

    # Axis margins
    ax.margins(x=0.07, y=0.15)
    ax2.margins(y=0.25)

    # ---------------------------------
    # Grid and styling
    # ---------------------------------

    ax.grid(
        True, which="major",
        linestyle="--", alpha=0.3
    )

    ax.grid(
        True, which="minor", axis="y",
        linestyle=":", alpha=0.12
    )

    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)

    # ---------------------------------
    # Combined legend
    # ---------------------------------

    handles1, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()

    ax.legend(
        handles1 + handles2,
        labels1 + labels2,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.10),
        ncol=3,
        frameon=False,
        fontsize=11
    )

    # Title
    fig.suptitle(
        "Lichess Total Games, Elite Games and Relative Participation",
        fontsize=17,
        fontweight="bold",
        y=1.02
    )

    plt.tight_layout()

    plt.savefig(os.path.join(path2save_fig, "lichess_games_per_year_plot.png"), dpi=300, bbox_inches="tight")
    plt.show()



def plot_opening_barplot(df: pd.DataFrame, path2savefig: str | Path):
    """Plot and save the 10 most frequently played elite chess openings."""
    filename = "top_10_most_played_opening.png"

    # Select top 10 openings
    plot_df = df.head(10)

    # Color palette
    colors = sns.color_palette("crest_r", n_colors=len(plot_df))

    # Initialize figure
    fig, ax = plt.subplots(figsize=(15, 8))

    # Bar plot
    bars = ax.bar(
        plot_df.index,
        plot_df["game_count"],
        color=colors,
        width=0.75,
        edgecolor="white",
        linewidth=1.2
    )

    # Annotate game counts
    ax.bar_label(
        bars,
        labels=[f"{count:,.0f}" for count in plot_df["game_count"]],
        padding=6,
        fontsize=10,
        fontweight="medium",
        color="#34495E"
    )

    # Axis labels
    ax.set_xlabel("Opening", fontsize=13, labelpad=15)
    ax.set_ylabel("Games", fontsize=13, labelpad=12)

    # Title
    ax.set_title(
        "Top 10 most played openings at Lichess in Elite Level",
        fontsize=17,
        fontweight="bold",
        pad=22
    )

    # Format y-axis with thousands separators
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))

    # Rotate opening names for readability
    plt.setp(
        ax.get_xticklabels(),
        rotation=35,
        ha="right",
        rotation_mode="anchor",
        fontsize=11
    )

    # Horizontal grid
    ax.set_axisbelow(True)
    ax.grid(
        axis="y",
        linestyle="--",
        linewidth=0.8,
        alpha=0.35
    )

    # Styling
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#B0B0B0")

    ax.set_ylim(0, plot_df["game_count"].max() * 1.15)

    fig.tight_layout()

    # Export figure
    fig.savefig(
        os.path.join(path2savefig, filename),
        dpi=300,
        bbox_inches="tight"
    )

    plt.show()
    plt.close(fig)

def plot_first_move_vs_wr_multibar(df: pd.DataFrame,
                                   path2savefig: str | Path):
    """Plot the distribution of game outcomes for each first move."""

    # Preserve the original popularity ranking
    first_moves = df["first_move"].unique()

    # Reshape the DataFrame
    plot_df = (
        df.pivot(
            index="first_move",
            columns="result",
            values="percentage"
        )
        .reindex(
            index=first_moves,
            columns=["1-0", "1/2-1/2", "0-1"]
        )
        .fillna(0)
    )

    # Figure initialization
    fig, ax = plt.subplots(figsize=(15, 8))

    # Bar configuration
    colors = sns.color_palette([
        "#EEEEEE",
        "#AAAAAA",
        "#333333"
    ])

    outcomes = [
        ("1-0", "White wins", colors[0], "#CCCCCC", "#333333"),
        ("1/2-1/2", "Draws", colors[1], "white", "#222222"),
        ("0-1", "Black wins", colors[2], "white", "white")
    ]

    bottom = np.zeros(len(plot_df))

    # Stacked bars
    for result, label, color, edgecolor, textcolor in outcomes:

        values = plot_df[result].to_numpy()

        bars = ax.bar(
            first_moves,
            values,
            bottom=bottom,
            width=0.7,
            color=color,
            edgecolor=edgecolor,
            linewidth=1.2,
            label=label
        )

        # Percentage annotations
        ax.bar_label(
            bars,
            labels=[f"{v:.2f}%" if v > 0 else "" for v in values],
            label_type="center",
            color=textcolor,
            fontsize=10,
            fontweight="bold"
        )

        bottom += values

    # Axis configuration
    ax.set_xlabel("First move", fontsize=13, labelpad=12)
    ax.set_ylabel("Percentage (%)", fontsize=13, labelpad=12)

    ax.set_ylim(0, 100)
    ax.set_yticks(np.arange(0, 101, 10))
    ax.tick_params(axis="both", labelsize=11)

    # Title
    ax.set_title(
        "First move vs winrate (%)",
        fontsize=17,
        fontweight="bold",
        pad=55
    )

    # Legend
    ax.legend(
        loc="lower center",
        bbox_to_anchor=(0.5, 1.01),
        ncol=3,
        frameon=False,
        fontsize=11
    )

    # Grid and styling
    ax.set_axisbelow(True)
    ax.grid(
        axis="y",
        linestyle="--",
        linewidth=0.8,
        alpha=0.3
    )

    ax.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    plt.savefig(os.path.join(path2savefig, "first_move_vs_wr_multibar.png"), dpi=300, bbox_inches="tight")
    plt.show()

def plot_qg_games_evolution(
    df: pd.DataFrame,
    path2savefig: str | Path
):
    """Plot the monthly evolution of Queen's Gambit games and popularity."""

    # Prepare data
    plot_df = df.copy()

    plot_df["Date"] = pd.to_datetime({
        "year": plot_df["Year"],
        "month": plot_df["Month"],
        "day": 1
    })

    plot_df = plot_df.sort_values("Date")

    plot_df["OtherGames"] = (
        plot_df["TotalGames"] - plot_df["QGGames"]
    )

    # Color palette
    LIGHT_BLUE = "#A8DADC"
    VIOLET = "#7251B5"
    TEAL = "#2A9D8F"
    GOLD = "#D49A52"

    # Identify release month
    release_month = (
        (plot_df["Year"] == 2020) &
        (plot_df["Month"] == 10)
    )

    # Initialize figure
    fig, (ax1, ax2) = plt.subplots(
        nrows=2,
        ncols=1,
        figsize=(18, 10),
        sharex=True,
        gridspec_kw={
            "height_ratios": [1.4, 1],
            "hspace": 0.18
        }
    )

    # ==========================================
    # Upper subplot: Absolute number of games
    # ==========================================

    ax1.bar(
        plot_df["Date"],
        plot_df["QGGames"],
        width=25,
        color=VIOLET,
        label="Queen's Gambit games",
        zorder=2
    )

    ax1.bar(
        plot_df["Date"],
        plot_df["OtherGames"],
        bottom=plot_df["QGGames"],
        width=25,
        color=LIGHT_BLUE,
        label="Other games",
        zorder=2
    )

    # Highlight October 2020
    ax1.bar(
        plot_df.loc[release_month, "Date"],
        plot_df.loc[release_month, "TotalGames"],
        width=25,
        facecolor="none",
        edgecolor=GOLD,
        linewidth=2,
        hatch="///",
        zorder=3
    )

    ax1.set_ylabel(
        "Games played",
        fontsize=13,
        labelpad=12
    )

    ax1.set_title(
        "Monthly distribution of elite games",
        fontsize=14,
        fontweight="medium",
        loc="left",
        pad=12
    )

    ax1.yaxis.set_major_formatter(
        StrMethodFormatter("{x:,.0f}")
    )

    ax1.set_ylim(bottom=0)

    # ==========================================
    # Lower subplot: Relative popularity
    # ==========================================

    ax2.fill_between(
        plot_df["Date"],
        plot_df["QGpercentage"],
        0,
        color=TEAL,
        alpha=0.25,
        zorder=2
    )

    ax2.plot(
        plot_df["Date"],
        plot_df["QGpercentage"],
        color=TEAL,
        linewidth=2.2,
        label="Queen's Gambit Opening popularity",
        zorder=3
    )

    ax2.plot(
        plot_df["Date"],
        plot_df["QGpercentage"],
        color=TEAL,
        linewidth=2.2,
        marker="o",
        markersize=6,
        markerfacecolor=TEAL,
        markeredgecolor="white",
        markeredgewidth=1,
        label="Queen's Gambit Opening popularity",
        zorder=3
    )

    # Highlight the corresponding percentage
    ax2.scatter(
        plot_df.loc[release_month, "Date"],
        plot_df.loc[release_month, "QGpercentage"],
        color=GOLD,
        edgecolor="white",
        linewidth=1.5,
        s=100,
        zorder=4
    )

    ax2.set_title(
        "Relative popularity of the Queen's Gambit Opening",
        fontsize=14,
        fontweight="medium",
        loc="left",
        pad=12
    )

    ax2.set_ylabel(
        "Queen's Gambit games (%)",
        fontsize=13,
        labelpad=12
    )

    ax2.set_xlabel(
        "Year-Month",
        fontsize=13,
        labelpad=12
    )

    ax2.yaxis.set_major_formatter(
        PercentFormatter(xmax=100, decimals=1)
    )

    ax2.set_ylim(bottom=0)

    # ==========================================
    # Common styling
    # ==========================================

    for ax in (ax1, ax2):

        ax.grid(
            axis="y",
            linestyle="--",
            linewidth=0.8,
            alpha=0.35
        )

        ax.set_axisbelow(True)

        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#B0B0B0")

        ax.tick_params(axis="both", labelsize=10)

        ax.margins(x=0.01)

    # ==========================================
    # Monthly temporal axis
    # ==========================================

    ax2.set_xticks(plot_df["Date"])

    ax2.xaxis.set_major_formatter(
        mdates.DateFormatter("%Y-%m")
    )

    plt.setp(
        ax2.get_xticklabels(),
        rotation=90,
        ha="center",
        fontsize=9
    )

    # Highlight October 2020 tick label
    for tick in ax2.get_xticklabels():
        if tick.get_text() == "2020-10":
            tick.set_color(GOLD)
            tick.set_fontweight("bold")

    # ==========================================
    # Title and combined legend
    # ==========================================

    fig.suptitle(
        "Evolution of the Queen's Gambit in Elite Lichess Games",
        fontsize=19,
        fontweight="bold",
        y=0.98
    )

    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()

    release_patch = Patch(
        facecolor="white",
        edgecolor=GOLD,
        hatch="///",
        linewidth=1.5,
        label="Queen's Gambit release (October 2020)"
    )

    fig.legend(
        handles=handles1 + handles2 + [release_patch],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.935),
        ncol=4,
        frameon=False,
        fontsize=11
    )

    fig.subplots_adjust(top=0.84, bottom=0.15)

    # ==========================================
    # Export figure
    # ==========================================

    fig.savefig(
        Path(path2savefig) / "qg_games_plots.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.show()
    plt.close(fig)

def plot_highest_level_games(
    df: pd.DataFrame,
    path2save_file: str | Path
):
    """Plot monthly highest-titled game activity from 2022 to 2024."""

    # Prepare data
    plot_df = df.copy().sort_values(["Year", "Month"])

    years = [2021, 2022, 2023]
    months = np.arange(1, 13)
    month_labels = list(month_abbr)[1:]

    # Color palette
    LIGHT_BLUE = "#56B4E9"
    VIOLET = "#9467BD"
    TEAL = "#2A9D8F"
    GOLD = "#D49A52"

    # Titled Tuesday format change
    EVENT_YEAR = 2022
    EVENT_MONTH = 2

    # Common axis limits for interannual comparison
    max_games = plot_df[
        ["TotalGames", "HighestTitledGames"]
    ].max().max()

    max_percentage = plot_df["TitledGamesPer"].max()

    # Initialize figure
    fig, axes = plt.subplots(
        nrows=3,
        ncols=1,
        figsize=(17, 15),
        gridspec_kw={"hspace": 0.40}
    )

    for ax, year in zip(axes, years):

        year_df = plot_df.loc[plot_df["Year"] == year]

        ax2 = ax.twinx()

        # ==========================================
        # Highlight February 2022
        # ==========================================

        if year == EVENT_YEAR:
            ax.axvspan(
                EVENT_MONTH - 0.5,
                EVENT_MONTH + 0.5,
                color=GOLD,
                alpha=0.20,
                zorder=0
            )

        # ==========================================
        # Primary axis: Absolute game counts
        # ==========================================

        for column, label, color in [
            ("TotalGames", "Total games", LIGHT_BLUE),
            ("HighestTitledGames", "Highest-titled games", VIOLET)
        ]:

            ax.plot(
                year_df["Month"],
                year_df[column],
                color=color,
                marker="o",
                markersize=8,
                markeredgecolor="white",
                markeredgewidth=1.2,
                linestyle="-",
                linewidth=1.8,
                label=label,
                zorder=3
            )

        # ==========================================
        # Secondary axis: Relative percentage
        # ==========================================

        ax2.plot(
            year_df["Month"],
            year_df["TitledGamesPer"],
            color=TEAL,
            marker="D",
            markersize=7,
            markeredgecolor="white",
            markeredgewidth=1.2,
            linestyle="--",
            linewidth=1.8,
            label="Highest-titled games (%)",
            zorder=4
        )

        # Annotate percentages
        for month, percentage in zip(
            year_df["Month"],
            year_df["TitledGamesPer"]
        ):
            ax2.annotate(
                f"{percentage:.2f}%",
                xy=(month, percentage),
                xytext=(0, -15),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=9,
                fontweight="medium",
                color=TEAL
            )



        # ==========================================
        # Axis formatting
        # ==========================================

        ax.set_xlim(0.5, 12.5)
        ax.set_ylim(0, max_games * 1.15)
        ax2.set_ylim(0, max_percentage * 1.25)

        ax.set_xticks(months)
        ax.set_xticklabels(month_labels)

        ax.set_ylabel(
            "Games played",
            fontsize=12,
            labelpad=12
        )

        ax2.set_ylabel(
            "Highest-titled games (%)",
            fontsize=12,
            color=TEAL,
            labelpad=12
        )

        ax.yaxis.set_major_formatter(
            StrMethodFormatter("{x:,.0f}")
        )

        ax2.yaxis.set_major_formatter(
            PercentFormatter(xmax=100, decimals=1)
        )

        # Subplot title
        ax.set_title(
            str(year),
            fontsize=15,
            fontweight="bold",
            loc="left",
            pad=12
        )

        # ==========================================
        # Styling
        # ==========================================

        ax.set_axisbelow(True)

        ax.grid(
            axis="y",
            linestyle="--",
            linewidth=0.8,
            alpha=0.30
        )

        ax.grid(
            axis="x",
            linestyle=":",
            linewidth=0.8,
            alpha=0.20
        )

        ax.spines["top"].set_visible(False)
        ax2.spines["top"].set_visible(False)

        ax.spines["left"].set_color("#B0B0B0")
        ax.spines["bottom"].set_color("#B0B0B0")
        ax2.spines["right"].set_color(TEAL)

        ax.tick_params(axis="both", labelsize=11)
        ax2.tick_params(axis="y", colors=TEAL, labelsize=11)

        # Highlight event month tick label
        if year == EVENT_YEAR:

            event_tick = ax.get_xticklabels()[EVENT_MONTH - 1]

            event_tick.set_color(GOLD)
            event_tick.set_fontweight("bold")

    # Common x-axis label
    axes[-1].set_xlabel(
        "Month",
        fontsize=13,
        labelpad=12
    )

    # ==========================================
    # Common title and legend
    # ==========================================

    fig.suptitle(
        "Monthly Evolution of Highest-Titled Games on Lichess (2021–2023)",
        fontsize=19,
        fontweight="bold",
        y=0.98
    )

    handles1, _ = axes[-1].get_legend_handles_labels()
    handles2, _ = ax2.get_legend_handles_labels()

    event_patch = Patch(
        facecolor=GOLD,
        alpha=0.30,
        label="Titled Tuesday format change (Feb 2022)"
    )

    fig.legend(
        handles=handles1 + handles2 + [event_patch],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.95),
        ncol=4,
        frameon=False,
        fontsize=11
    )

    fig.subplots_adjust(top=0.89, bottom=0.07)

    # ==========================================
    # Export figure
    # ==========================================

    fig.savefig(
        Path(path2save_file) / "highest_titled_games.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.show()
    plt.close(fig)

def plot_caro_kann_games(
    df: pd.DataFrame,
    path2save_fig: str | Path
):
    """Plot the monthly popularity of the Caro-Kann Defence against 1.e4."""

    # Prepare data
    plot_df = df.copy().sort_values(["Year", "Month"])

    years = sorted(plot_df["Year"].unique())
    months = np.arange(1, 13)
    month_labels = list(month_abbr)[1:]

    # Color palette
    TEAL = "#2A9D8F"
    DARK_TEAL = "#217D72"
    GOLD = "#D49A52"
    DARK_GOLD = "#A66A20"
    VIOLET = "#9467BD"

    # GothamChess growth period
    EVENT_START = (2022, 12)
    EVENT_END = (2023, 2)

    # Overall weighted percentage
    overall_percentage = (
        plot_df["CaroKannGames"].sum()
        / plot_df["TotalE4Games"].sum()
    ) * 100

    # Common y-axis limit
    max_percentage = plot_df["CaroKannGamesPer"].max()

    # Initialize figure
    fig, axes = plt.subplots(
        nrows=len(years),
        ncols=1,
        figsize=(17, 4.5 * len(years)),
        sharey=True,
        gridspec_kw={"hspace": 0.40}
    )

    axes = np.atleast_1d(axes)

    for ax, year in zip(axes, years):

        year_df = plot_df.loc[plot_df["Year"] == year]

        # ==========================================
        # Highlight GothamChess growth period
        # ==========================================

        highlighted_months = [
            month for month in months
            if EVENT_START <= (year, month) <= EVENT_END
        ]

        if highlighted_months:
            ax.axvspan(
                min(highlighted_months) - 0.5,
                max(highlighted_months) + 0.5,
                color=GOLD,
                alpha=0.20,
                zorder=0
            )

        # ==========================================
        # Area plot
        # ==========================================

        ax.fill_between(
            year_df["Month"],
            year_df["CaroKannGamesPer"],
            0,
            color=TEAL,
            alpha=0.20,
            zorder=2
        )

        line, = ax.plot(
            year_df["Month"],
            year_df["CaroKannGamesPer"],
            color=TEAL,
            linewidth=2.2,
            marker="o",
            markersize=8,
            markerfacecolor=TEAL,
            markeredgecolor="white",
            markeredgewidth=1.3,
            label="Caro-Kann responses to 1.e4",
            zorder=4
        )

        # ==========================================
        # Overall weighted average
        # ==========================================

        average_line = ax.axhline(
            y=overall_percentage,
            color=VIOLET,
            linestyle="--",
            linewidth=1.6,
            alpha=0.85,
            label=f"Overall weighted average ({overall_percentage:.2f}%)",
            zorder=3
        )

        # ==========================================
        # Highlight event markers
        # ==========================================

        event_df = year_df.loc[
            year_df["Month"].isin(highlighted_months)
        ]

        ax.scatter(
            event_df["Month"],
            event_df["CaroKannGamesPer"],
            color=GOLD,
            edgecolor="white",
            linewidth=1.5,
            s=110,
            zorder=5
        )

        # ==========================================
        # Percentage annotations
        # ==========================================

        for month, percentage in zip(
            year_df["Month"],
            year_df["CaroKannGamesPer"]
        ):

            highlighted = month in highlighted_months

            ax.annotate(
                f"{percentage:.2f}%",
                xy=(month, percentage),
                xytext=(0, 12),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=10,
                fontweight="bold" if highlighted else "medium",
                color=DARK_GOLD if highlighted else DARK_TEAL,
                zorder=6
            )

        # ==========================================
        # Axis formatting
        # ==========================================

        ax.set_xlim(0.5, 12.5)
        ax.set_ylim(0, max_percentage * 1.25)

        ax.set_xticks(months)
        ax.set_xticklabels(month_labels)

        ax.set_ylabel(
            "Caro-Kann responses to 1.e4 (%)",
            fontsize=12,
            labelpad=12
        )

        ax.yaxis.set_major_formatter(
            PercentFormatter(xmax=100, decimals=1)
        )

        ax.set_title(
            str(year),
            fontsize=15,
            fontweight="bold",
            loc="left",
            pad=12
        )

        # Highlight corresponding month labels
        for month in highlighted_months:

            tick = ax.get_xticklabels()[month - 1]

            tick.set_color(DARK_GOLD)
            tick.set_fontweight("bold")

        # ==========================================
        # Styling
        # ==========================================

        ax.set_axisbelow(True)

        ax.grid(
            axis="y",
            linestyle="--",
            linewidth=0.8,
            alpha=0.30
        )

        ax.grid(
            axis="x",
            linestyle=":",
            linewidth=0.8,
            alpha=0.20
        )

        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#B0B0B0")

        ax.tick_params(axis="both", labelsize=11)

    # Common x-axis label
    axes[-1].set_xlabel(
        "Month",
        fontsize=13,
        labelpad=12
    )

    # ==========================================
    # Common title and legend
    # ==========================================

    fig.suptitle(
        f"Monthly Popularity of the Caro-Kann Defence Against 1.e4 "
        f"in Elite Lichess Games ({min(years)}–{max(years)})",
        fontsize=18,
        fontweight="bold",
        y=0.98
    )

    event_patch = Patch(
        facecolor=GOLD,
        alpha=0.30,
        label="GothamChess channel growth (Dec 2022 – Feb 2023)"
    )

    fig.legend(
        handles=[line, average_line, event_patch],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.945),
        ncol=3,
        frameon=False,
        fontsize=11
    )

    fig.subplots_adjust(top=0.87, bottom=0.07)

    # ==========================================
    # Export figure
    # ==========================================

    fig.savefig(
        Path(path2save_fig) / "caro_kann_games_plots.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.show()
    plt.close(fig)

def plot_2024_candidates_effect(
    df: pd.DataFrame,
    path2save_fig: str | Path
):
    """Plot monthly Queen's Gambit Accepted popularity as a heatmap."""

    # Prepare data
    plot_df = (
        df.pivot(
            index="Month",
            columns="Year",
            values="QGAGamesPer"
        )
        .reindex(index=range(1, 13), columns=[2024, 2025])
    )

    # Month labels
    plot_df.index = list(month_abbr)[1:]

    # Color palette
    GOLD = "#D49A52"
    DARK_GREY = "#34495E"

    # Candidates Tournament
    EVENT_YEAR = 2024
    EVENT_MONTH = 4

    # Initialize figure
    fig, ax = plt.subplots(figsize=(9, 11))

    # ==========================================
    # Heatmap
    # ==========================================

    sns.heatmap(
        plot_df / 100,
        cmap="crest",
        annot=True,
        fmt=".2%",
        annot_kws={
            "fontsize": 12,
            "fontweight": "medium"
        },
        linewidths=2,
        linecolor="white",
        cbar=True,
        cbar_kws={
            "label": "Queen's Gambit Accepted (%)",
            "shrink": 0.75,
            "pad": 0.06,
            "format": PercentFormatter(
                xmax=1,
                decimals=1
            )
        },
        ax=ax
    )

    # ==========================================
    # Highlight April 2024
    # ==========================================

    event_col = plot_df.columns.get_loc(EVENT_YEAR)
    event_row = EVENT_MONTH - 1

    ax.add_patch(
        Rectangle(
            (event_col, event_row),
            width=1,
            height=1,
            fill=False,
            edgecolor=GOLD,
            linewidth=4,
            zorder=5
        )
    )

    # ==========================================
    # Axis formatting
    # ==========================================

    ax.set_xlabel(
        "Year",
        fontsize=13,
        labelpad=15
    )

    ax.set_ylabel(
        "Month",
        fontsize=13,
        labelpad=15
    )

    ax.tick_params(
        axis="both",
        labelsize=12,
        length=0
    )

    plt.setp(
        ax.get_yticklabels(),
        rotation=0
    )

    plt.setp(
        ax.get_xticklabels(),
        rotation=0,
        fontweight="bold"
    )

    # Highlight April label
    april_tick = ax.get_yticklabels()[event_row]

    april_tick.set_color(GOLD)
    april_tick.set_fontweight("bold")

    # ==========================================
    # Colorbar formatting
    # ==========================================

    cbar = ax.collections[0].colorbar

    cbar.ax.tick_params(labelsize=10)

    cbar.set_label(
        "QGA / Queen's Gambit games (%)",
        fontsize=12,
        labelpad=15
    )

    # ==========================================
    # Title and legend
    # ==========================================

    fig.suptitle(
        "Monthly Popularity of the Queen's Gambit Accepted",
        fontsize=17,
        fontweight="bold",
        y=0.98
    )

    event_patch = Patch(
        facecolor="none",
        edgecolor=GOLD,
        linewidth=2.5,
        label="Candidates Tournament (April 2024)"
    )

    fig.legend(
        handles=[event_patch],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.945),
        frameon=False,
        fontsize=11,
        labelcolor=DARK_GREY
    )

    fig.subplots_adjust(
        top=0.88,
        bottom=0.09,
        left=0.13,
        right=0.95
    )

    # ==========================================
    # Export figure
    # ==========================================

    fig.savefig(
        Path(path2save_fig) / "2024_candidates_effect.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.show()
    plt.close(fig)