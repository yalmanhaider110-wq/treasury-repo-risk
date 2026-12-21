"""Printable credit memo and GitHub-native figures for the frozen case."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

INK, TEAL, RUST, MUTED, RULE = "#17333C", "#086960", "#A64129", "#486169", "#CDDBD6"
PAPER = "#FAFAF6"


def chart_style(ax):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelcolor=MUTED)
    ax.grid(axis="x", color=RULE, linewidth=0.65)
    ax.set_axisbelow(True)


def figures(out, case, terms, families, rows):
    plt.rcParams.update(
        {
            "text.parse_math": False,
            "font.family": "DejaVu Sans",
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.facecolor": PAPER,
            "figure.facecolor": PAPER,
            "font.size": 10,
        }
    )
    hard = case["exposure_limit_mm"]
    target = hard * case["origination_target_pct_of_limit"] / 100
    levels = [x for x in families if x["option"] == "Desk request"]
    second = [x for x in families if x["option"] == "Committee quote"]
    fig, ax = plt.subplots(figsize=(10, 4.8))
    fig.subplots_adjust(left=0.23, right=0.94, bottom=0.16, top=0.78)
    fig.text(
        0.035, 0.925, "Collateral shortfall by stress", fontsize=23, fontweight="bold"
    )
    fig.text(
        0.035,
        0.875,
        "Peak unsecured exposure by joint scenario family  /  USD millions",
        color=MUTED,
    )
    loc = np.arange(len(levels))[::-1]
    chart_style(ax)
    for group, y, color, label in [
        (levels, loc + 0.14, RUST, "Desk request"),
        (second, loc - 0.14, TEAL, "Committee quote"),
    ]:
        if not group:
            continue
        vals = [x["exposure_mm"] for x in group]
        ax.barh(y, vals, height=0.23, color=color, label=label)
        for yy, v in zip(y, vals):
            ax.text(v + 0.22, yy, f"{v:.2f}", va="center", fontsize=8, color=color)
    ax.set_yticks(loc, [s["family"] for s in levels])
    cap = max(hard, max(v["exposure_mm"] for v in levels))
    ax.set_xlim(0, cap * 1.16)
    ax.axvline(hard, color=INK, ls="--", lw=1)
    ax.set_xlabel("USD millions")
    ax.legend(
        frameon=False,
        loc="upper right",
        bbox_to_anchor=(1.03, 1.22),
        ncol=2,
        fontsize=9,
    )
    fig.text(
        0.035,
        0.03,
        f"Hard limit (dashed)  ${hard:.1f}m     /     Origination target  ${target:.1f}m     /     Case date  {case['case_date']}",
        fontsize=9,
        color=MUTED,
    )
    fig.savefig(out / "stress-comparison.png", dpi=160)
    plt.close(fig)

    day = np.array([r["end"] for r in rows], dtype="datetime64[D]")
    loss = 100 * np.array([r["realized_loss"] for r in rows])
    hist = 100 * np.array([r["hs_var"] for r in rows])
    exceptions = loss > hist
    fig, ax = plt.subplots(figsize=(10, 4.3))
    fig.subplots_adjust(left=0.075, right=0.975, bottom=0.16, top=0.76)
    fig.text(
        0.035, 0.92, "Where the 99% forecast missed", fontsize=22, fontweight="bold"
    )
    fig.text(
        0.035,
        0.845,
        "Five-session price loss on the 30-year par proxy  /  Non-overlapping outcomes",
        color=MUTED,
    )
    ax.spines[:].set_visible(False)
    ax.grid(axis="y", color=RULE, linewidth=0.65)
    ax.tick_params(length=0, labelcolor=MUTED)
    ax.axhline(0, color=MUTED, lw=0.7)
    ax.plot(day, loss, color="#83A09F", lw=0.85, label="Realized price loss")
    ax.plot(day, hist, color=TEAL, lw=1.65, label="Historical 99% VaR")
    ax.scatter(
        day[exceptions], loss[exceptions], s=19, color=RUST, label="Exception", zorder=4
    )
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}%"))
    ax.legend(
        frameon=False, loc="lower left", ncol=3, bbox_to_anchor=(0, -0.23), fontsize=9
    )
    fig.savefig(out / "coverage.png", dpi=160)
    plt.close(fig)


def committee_pdf(path, case, terms, detail, stats):
    """The one-page memo communicates the decision in this fixed case study."""
    options = {t["option"]: t for t in terms}
    ask = options["Desk request"]
    quote = options.get("Committee quote")
    hard = case["exposure_limit_mm"]
    target = hard * case["origination_target_pct_of_limit"] / 100
    pdf = canvas.Canvas(str(path), pagesize=letter, invariant=1)
    pdf.setTitle("Treasury repo | Credit committee decision")
    pdf.setAuthor("Yalman Jaffri")
    pdf.setCreator("Treasury repo risk review")
    pdf.setSubject("Conditional approval terms for a simulated Treasury reverse repo")

    def line(y):
        pdf.setStrokeColor(colors.HexColor(RULE))
        pdf.line(44, y, 568, y)

    def txt(x, y, s, size=10, font="Helvetica", color=INK):
        pdf.setFillColor(colors.HexColor(color))
        pdf.setFont(font, size)
        pdf.drawString(x, y, s)

    def para(y, s, size=10.3):
        for row in simpleSplit(s, "Helvetica", size, 521):
            txt(44, y, row, size)
            y -= 14
        return y

    def label(y, s):
        txt(44, y, s, 9, "Helvetica-Bold", TEAL)

    pdf.setFillColor(colors.HexColor(INK))
    pdf.rect(0, 783, 612, 9, fill=1, stroke=0)
    txt(44, 752, "CREDIT COMMITTEE  /  SECURITIES FINANCING", 9, "Helvetica-Bold", TEAL)
    txt(449, 752, case["case_date"] + "  |  USD", 9, "Helvetica", MUTED)
    txt(44, 705, "Terms for the Treasury repo", 30, "Times-Bold")
    txt(
        44,
        680,
        "Independent risk review   /   Yalman Jaffri   /   Simulated borrower",
        10,
        "Helvetica",
        MUTED,
    )
    line(662)
    quote_text = (
        f"Counter the desk's {ask['haircut_pct']:g}% haircut at {quote['haircut_pct']:g}% on the full ${ask['cash_mm']:g}m. "
        f"This leaves ${quote['headroom_mm']:.2f}m of headroom against the ${hard:g}m hard limit."
        if quote
        else "Escalate the request. No full-size haircut on the quote grid meets the origination target."
    )
    para(634, quote_text, 13)
    y = 569
    for x, value, caption in [
        (44, f"${ask['exposure_mm']:.2f}m", "REQUESTED TERMS"),
        (226, f"${detail['invalid_pooled_peak_mm']:.2f}m", "INVALID POOLED RESULT"),
        (410, f"${target:.2f}m", "ORIGINATION TARGET"),
    ]:
        txt(x, y, value, 25, "Times-Bold")
        txt(x, y - 17, caption, 8, "Helvetica-Bold", MUTED)
    line(533)
    label(513, "WHY THE REQUEST BREACHES")
    para(
        494,
        f"In the {ask['scenario'].lower()} scenario, the new loan claim reaches ${detail['ticket_claim_mm']:.2f}m against ${detail['ticket_liquidation_proceeds_mm']:.2f}m of sale proceeds. Only collateral in the same agreement offsets the gap. Pooling the other agreement's surplus understates peak exposure by ${ask['exposure_mm'] - detail['invalid_pooled_peak_mm']:.2f}m.",
    )
    label(429, "TERMS THE DESK CAN OFFER")
    for x, title in [
        (44, "Structure"),
        (235, "Cash"),
        (306, "Haircut"),
        (380, "2Y weight"),
        (471, "Peak exposure"),
    ]:
        txt(x, 408, title, 9, "Helvetica-Bold", MUTED)
    line(400)
    y = 383
    for row in terms:
        if row["option"] in ("Existing only", "Desk request"):
            continue
        vals = [
            row["option"],
            f"${row['cash_mm']:g}m",
            f"{row['haircut_pct']:g}%",
            f"{row['short_share_pct']:g}%",
            f"${row['exposure_mm']:.2f}m",
        ]
        for x, v in zip([44, 235, 306, 380, 471], vals):
            txt(
                x,
                y,
                v,
                10,
                "Helvetica-Bold" if row["option"] == "Committee quote" else "Helvetica",
            )
        line(y - 7)
        y -= 26
    floor = options.get("Hard-limit floor")
    if quote and floor:
        para(
            263,
            f"The {floor['haircut_pct']:g}% floor clears the hard limit. The origination target reserves {100 - case['origination_target_pct_of_limit']:g}% of that limit for slippage. The full-size committee quote requires ${quote['collateral_mm'] - ask['collateral_mm']:.2f}m more opening collateral than the desk proposed.",
        )
    label(201, "BEFORE EXECUTION")
    para(
        182,
        "Credit confirms the agreement boundary with Legal. Collateral Operations verifies the deliverable securities, daily margin process and sale-cost assumptions. Reprice the book after a collateral change or missed margin call. Escalate any hard-limit breach.",
    )
    line(126)
    txt(44, 108, "Model challenge", 10, "Helvetica-Bold")
    para(
        93,
        f"The historical 99% market-loss forecast missed {stats[0]['exceptions']} of {stats[0]['windows']} five-session outcomes. This test covers the price proxy only. Actual close-out costs, enforceability and default behavior require separate evidence.",
        9.2,
    )
    txt(
        44,
        38,
        "Source: U.S. Treasury daily par yields, 2015-2025. Terms, policies and shocks are illustrative.",
        8.3,
        "Helvetica",
        MUTED,
    )
    pdf.showPage()
    pdf.save()
