# -*- coding: utf-8 -*-
"""图表工厂：S1 学术黑白风格，输出 PNG(300dpi)/SVG/PDF。

每张图返回 (fig, caption_ru, caption_zh)，图注文本统一由 ctx.caption 生成，
这样 Word 里「Рисунок N — ...」的编号可以自动递增。
"""
from __future__ import annotations
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from . import theme
from .theme import INK, G1, G2, G3, FILLS, HATCHES, MARKERS

STAGE_RU = {"до": "до", "после": "после"}
STAGE_ZH = {"до": "前测", "после": "后测"}
GROUP_FILL = {"ЭГ": ("#ffffff", "////"), "КГ": ("#d9d9d9", "")}


def _arrays(cfg):
    keys = cfg["_keys"]
    data = {}
    for r in cfg["_rows"]:
        data.setdefault((r["group"], r["stage"]), []).append(r)
    out = {}
    for (g, s), rows in data.items():
        out[(g, s)] = {k: np.array([r["values"][k] for r in rows], float) for k in keys}
        out[(g, s)]["__all__"] = np.array(
            [np.nanmean([r["values"][k] for k in keys]) for r in rows], float)
    return out


def _se(x):
    x = np.asarray(x, float)
    return float(x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 1 else 0.0


def _ylim(ax, top=5.5):
    ax.set_ylim(1, top)
    ax.set_yticks([1, 2, 3, 4, 5])


# ---------------------------------------------------------------- 1. 分组柱状
def fig_bars(ctx, arrays):
    keys = ctx.cfg["_keys"]
    inds = {i["key"]: i for i in ctx.cfg["indicators"]}
    lang = ctx.lang
    fig, ax = plt.subplots(figsize=(6.9, 3.5))
    n = len(keys)
    w = 0.2
    xs = np.arange(n)
    order = [("ЭГ", "до"), ("ЭГ", "после"), ("КГ", "до"), ("КГ", "после")]
    for i, (g, s) in enumerate(order):
        vals = [float(np.nanmean(arrays[(g, s)][k])) for k in keys]
        errs = [_se(arrays[(g, s)][k]) for k in keys]
        face, hatch = GROUP_FILL[g]
        if s == "после":
            face, hatch = ("#8c8c8c", "") if g == "ЭГ" else ("#c8c8c8", "\\\\")
        ax.bar(xs + (i - 1.5) * w, vals, w, yerr=errs, capsize=2.2,
               color=face, edgecolor=INK, linewidth=0.7, hatch=hatch,
               error_kw={"elinewidth": 0.7, "ecolor": INK, "capthick": 0.7},
               label=f"{g} ({'до' if s == 'до' else 'после'})")
    ax.set_xticks(xs)
    ax.set_xticklabels([theme.label(inds[k]["ru"], inds[k]["zh"], lang) if lang != "both"
                        else inds[k]["zh"] for k in keys], fontsize=8.5)
    ax.set_ylabel(theme.label("Средний балл", "平均分", lang, " "))
    _ylim(ax)
    ax.legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.16))
    ax.set_axisbelow(True)
    ax.yaxis.grid(True, color="#dddddd", linewidth=0.6)
    return fig, ("Средние баллы по показателям до и после эксперимента (M ± SE)",
                 "实验前后各指标平均分（M ± SE）")


# ---------------------------------------------------------------- 2. 箱线图
def fig_box(ctx, arrays):
    lang = ctx.lang
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    series = [("ЭГ", "до"), ("ЭГ", "после"), ("КГ", "до"), ("КГ", "после")]
    data = [arrays[s]["__all__"] for s in series]
    bp = ax.boxplot(data, widths=0.55, patch_artist=True, showfliers=True,
                    medianprops={"color": INK, "linewidth": 1.2},
                    whiskerprops={"color": INK, "linewidth": 0.8},
                    capprops={"color": INK, "linewidth": 0.8},
                    flierprops={"marker": "o", "markersize": 3, "markerfacecolor": "#ffffff",
                                "markeredgecolor": G1, "markeredgewidth": 0.6})
    for patch, (g, s) in zip(bp["boxes"], series):
        if s == "после":
            patch.set_facecolor("#8c8c8c" if g == "ЭГ" else "#c8c8c8")
            patch.set_hatch("" if g == "ЭГ" else "\\\\")
        else:
            patch.set_facecolor("#ffffff" if g == "ЭГ" else "#d9d9d9")
            patch.set_hatch("////" if g == "ЭГ" else "")
        patch.set_edgecolor(INK)
        patch.set_linewidth(0.8)
    ax.set_xticks(range(1, 5))
    ax.set_xticklabels([f"{g}\n{STAGE_ZH[s] if lang == 'zh' else STAGE_RU[s]}" for g, s in series],
                       fontsize=8.5)
    ax.set_ylabel(theme.label("Интегральный балл", "综合分", lang, " "))
    _ylim(ax)
    ax.yaxis.grid(True, color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    return fig, ("Распределение интегрального балла по группам и срезам",
                 "各组分数的箱线分布")


# ---------------------------------------------------------------- 3. 动态曲线
def fig_lines(ctx, arrays):
    lang = ctx.lang
    fig, ax = plt.subplots(figsize=(4.6, 3.3))
    x = [0, 1]
    for g, ls, mk in (("ЭГ", "-", "o"), ("КГ", "--", "s")):
        m = [float(np.nanmean(arrays[(g, s)]["__all__"])) for s in ("до", "после")]
        e = [_se(arrays[(g, s)]["__all__"]) for s in ("до", "после")]
        ax.errorbar(x, m, yerr=e, linestyle=ls, marker=mk, color=INK, markersize=5,
                    capsize=3, linewidth=1.0, markerfacecolor="#ffffff" if g == "ЭГ" else G2,
                    label=theme.label("ЭГ" if g == "ЭГ" else "КГ", "实验组" if g == "ЭГ" else "对照组", lang, " "))
    ax.set_xticks(x)
    ax.set_xticklabels([theme.label("до", "前测", lang, " "), theme.label("после", "后测", lang, " ")])
    ax.set_ylabel(theme.label("Интегральный балл", "综合分", lang, " "))
    _ylim(ax)
    ax.legend(frameon=False, loc="upper left")
    ax.yaxis.grid(True, color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.set_xlim(-0.25, 1.25)
    return fig, ("Динамика интегрального балла от констатирующего к контрольному срезу (M ± SE)",
                 "综合分从前测到后测的动态变化（M ± SE）")


# ---------------------------------------------------------------- 4. 增益直方
def fig_hist(ctx, arrays):
    lang = ctx.lang
    d_eg = arrays[("ЭГ", "после")]["__all__"] - arrays[("ЭГ", "до")]["__all__"]
    d_cg = arrays[("КГ", "после")]["__all__"] - arrays[("КГ", "до")]["__all__"]
    fig, ax = plt.subplots(figsize=(4.8, 3.3))
    bins = np.arange(-3, 3.51, 0.5)
    ax.hist(d_cg, bins=bins, color="#d9d9d9", edgecolor=INK, linewidth=0.6, hatch="\\\\",
            label=theme.label("КГ", "对照组", lang, " "))
    ax.hist(d_eg, bins=bins, histtype="step", color=INK, linewidth=1.2,
            label=theme.label("ЭГ", "实验组", lang, " "))
    ax.axvline(0, color=G2, linewidth=0.8, linestyle=":")
    ax.set_xlabel(theme.label("Прирост балла (Δ)", "得分增益（Δ）", lang, " "))
    ax.set_ylabel(theme.label("Число участников", "人数", lang, " "))
    ax.legend(frameon=False)
    ax.yaxis.grid(True, color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    return fig, ("Распределение прироста интегрального балла в группах",
                 "各组得分增益的分布")


# ---------------------------------------------------------------- 5. 散点+回归
def fig_scatter(ctx):
    import json, os
    lang = ctx.lang
    # стаж 与 прирост: берём из «Участники» через xlsx, если есть; иначе пропускаем
    path = os.path.join(ctx.dir, "data.xlsx")
    ages, exps = {}, {}
    try:
        from openpyxl import load_workbook
        wb = load_workbook(path, data_only=True)
        ws = wb["Участники"]
        for r in ws.iter_rows(min_row=2, values_only=True):
            if r and r[0]:
                exps[str(r[0])] = float(r[3] or 0)
    except Exception:
        pass
    if not exps:
        return None
    rows = {}
    for r in ctx.cfg["_rows"]:
        rows.setdefault(r["id"], {})[r["stage"]] = r
    xs, ys, groups = [], [], []
    for pid, d in rows.items():
        if "до" in d and "после" in d and pid in exps:
            m0 = float(np.nanmean(list(d["до"]["values"].values())))
            m1 = float(np.nanmean(list(d["после"]["values"].values())))
            xs.append(exps[pid]); ys.append(m1 - m0); groups.append(d["после"]["group"])
    if len(xs) < 5:
        return None
    x = np.array(xs); y = np.array(ys)
    fig, ax = plt.subplots(figsize=(4.6, 3.3))
    for g, mk, face in (("ЭГ", "o", "#ffffff"), ("КГ", "s", G2)):
        m = np.array([gg == g for gg in groups])
        ax.scatter(x[m], y[m], marker=mk, s=26, facecolors=face, edgecolors=INK,
                   linewidths=0.8, label=theme.label(g, "实验组" if g == "ЭГ" else "对照组", lang, " "))
    if len(x) > 2:
        k, b = np.polyfit(x, y, 1)
        xx = np.linspace(x.min(), x.max(), 50)
        ax.plot(xx, k * xx + b, color=INK, linewidth=0.9, linestyle="--")
        from scipy import stats as st
        r, p = st.pearsonr(x, y)
        ax.text(0.03, 0.95, f"r = {r:.2f}\n" + ("p < 0,05" if p < 0.05 else "p > 0,05"),
                transform=ax.transAxes, va="top", fontsize=8.5)
    ax.set_xlabel(theme.label("Стаж занятий, лет", "学习年限（年）", lang, " "))
    ax.set_ylabel(theme.label("Прирост балла (Δ)", "得分增益（Δ）", lang, " "))
    ax.legend(frameon=False, loc="lower right")
    ax.grid(True, color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    return fig, ("Связь стажа занятий и прироста интегрального балла",
                 "学习年限与得分增益的关系")


# ---------------------------------------------------------------- 6. 等级构成
def fig_levels(ctx, arrays):
    lang = ctx.lang
    fig, ax = plt.subplots(figsize=(3.9, 3.2))
    groups = ["ЭГ", "КГ"]
    low, mid, high = [], [], []
    for g in groups:
        x = arrays[(g, "после")]["__all__"]
        n = len(x)
        low.append((x <= 2).sum() / n * 100)
        mid.append(((x > 2) & (x < 4)).sum() / n * 100)
        high.append((x >= 4).sum() / n * 100)
    xs = np.arange(2)
    ax.bar(xs, low, 0.5, color="#ffffff", edgecolor=INK, linewidth=0.8, hatch="....", label=theme.label("низкий", "低", lang, " "))
    ax.bar(xs, mid, 0.5, bottom=low, color="#d9d9d9", edgecolor=INK, linewidth=0.8, label=theme.label("средний", "中", lang, " "))
    ax.bar(xs, high, 0.5, bottom=np.array(low) + np.array(mid), color="#8c8c8c",
           edgecolor=INK, linewidth=0.8, label=theme.label("высокий", "高", lang, " "))
    for i, v in enumerate(np.array(low) + np.array(mid) + np.array(high)):
        ax.text(i, min(v + 1.5, 102), f"{v:.0f}%", ha="center", fontsize=8)
    ax.set_xticks(xs)
    ax.set_xticklabels([theme.label(g, "实验组" if g == "ЭГ" else "对照组", lang, "\n") for g in groups])
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False,
              fontsize=8.5, handlelength=2.4)
    ax.set_ylabel(theme.label("Доля участников, %", "占比（%）", lang, " "))
    ax.set_ylim(0, 110)
    ax.set_axisbelow(True)
    return fig, ("Распределение участников по уровням после эксперимента",
                 "实验后被试的等级分布")


# ---------------------------------------------------------------- 7. 差值点图
def fig_effect(ctx, arrays):
    keys = ctx.cfg["_keys"]
    inds = {i["key"]: i for i in ctx.cfg["indicators"]}
    lang = ctx.lang
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    ys = np.arange(len(keys))
    for j, (g, mk, face) in enumerate((("ЭГ", "o", INK), ("КГ", "s", "#ffffff"))):
        deltas, cis = [], []
        for k in keys:
            a, b = arrays[(g, "до")][k], arrays[(g, "после")][k]
            d = float(b.mean() - a.mean())
            se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
            deltas.append(d)
            cis.append(1.96 * se)
        ax.errorbar(deltas, ys + (0.14 if j == 0 else -0.14), xerr=cis, fmt=mk,
                    color=INK, markerfacecolor=face, markersize=5, capsize=2.5,
                    linewidth=0.9, elinewidth=0.8,
                    label=theme.label(g, "实验组" if g == "ЭГ" else "对照组", lang, " "))
    ax.axvline(0, color=G2, linestyle=":", linewidth=0.9)
    ax.set_yticks(ys)
    ax.set_yticklabels([inds[k]["ru"] if lang == "ru" else inds[k]["zh"] for k in keys], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlabel(theme.label("Разность средних «после – до» (95 % ДИ)",
                              "前后均分差（95% CI）", lang, " "))
    ax.legend(frameon=False, loc="lower right")
    ax.grid(True, axis="x", color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    return fig, ("Величина сдвига по показателям в группах (95 % доверительный интервал)",
                 "各指标组内变化的幅度（95% 置信区间）")


# ---------------------------------------------------------------- 8. 水平：按标准
def _criteria_of(stats):
    """[(criterion dict, levels list)] без интегрального балла"""
    lv = (stats or {}).get("levels") or {}
    crit = [c for c in (lv.get("criteria") or [])
            if c.get("key") not in ("integral", "ИТОГО / 总分")]
    return crit, (lv.get("levels") or [])


LEVEL_STYLE = [("low", "#ffffff", "...."), ("medium", "#d9d9d9", ""), ("high", "#8c8c8c", "")]


def _wrap(s, n=24):
    s = str(s)
    if len(s) <= n:
        return s
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n and cur:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return "\\n".join(lines)


def fig_levels_criteria(ctx, stats):
    crit, levels = _criteria_of(stats)
    lang = ctx.lang
    if not crit or not levels:
        return None, None
    n = len(crit)
    cols = min(3, n)
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(3.15 * cols + 0.3, 2.9 * rows + 0.75),
                             sharey=True, squeeze=False)
    combos = [("ЭГ", "до"), ("ЭГ", "после"), ("КГ", "до"), ("КГ", "после")]
    by_key = {"low": levels[0], "medium": levels[1], "high": levels[2]} if len(levels) >= 3 else {}
    handles = []
    for key, color, hatch in LEVEL_STYLE:
        lv = by_key.get(key)
        if not lv:
            continue
        handles.append(Patch(facecolor=color, edgecolor=INK, hatch=hatch, linewidth=0.7,
                             label=theme.label(lv["ru"], lv["zh"], lang, " ")))
    for idx, c in enumerate(crit):
        ax = axes[idx // cols][idx % cols]
        xs = np.arange(len(combos))
        bottom = np.zeros(len(combos))
        for key, color, hatch in LEVEL_STYLE:
            lv = by_key.get(key)
            if not lv:
                continue
            vals = np.array([c["dist"].get(f"{g}|{s}", {}).get(key, {}).get("pct", 0.0)
                             for g, s in combos], float)
            ax.bar(xs, vals, 0.62, bottom=bottom, color=color, edgecolor=INK,
                   linewidth=0.7, hatch=hatch)
            bottom += vals
        for i in xs:
            ax.text(i, min(bottom[i] + 2.0, 108), f"{bottom[i]:.0f}", ha="center", fontsize=7)
        ax.set_xticks(xs)
        ax.set_xticklabels([theme.label(g, "实验组" if g == "ЭГ" else "对照组", lang)
                            + "\n" + theme.label(s, STAGE_ZH.get(s, s), lang)
                            for g, s in combos], fontsize=7)
        if idx % cols == 0:
            ax.set_ylabel(theme.label("Доля участников, %", "占比（%）", lang, " "), fontsize=9)
        ax.set_ylim(0, 112)
        ax.set_yticks([0, 25, 50, 75, 100])
        ax.set_title(_wrap(theme.label(c["ru"], c["zh"], lang, " "), 26), fontsize=8.3, pad=4)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", labelsize=8)
    for j in range(n, rows * cols):
        axes[j // cols][j % cols].set_visible(False)
    fig.legend(handles=handles, loc="upper center", ncol=len(handles), frameon=False,
               fontsize=8.5, bbox_to_anchor=(0.5, 1.0), handlelength=2.0)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    return fig, ("Распределение участников по уровням сформированности критериев в ЭГ и КГ (до и после), %",
                 "实验组与对照组在各准则上的等级分布（前后测，%）")


# ---------------------------------------------------------------- 9. 动态：按标准
def fig_dynamics_criteria(ctx, stats):
    crit, _ = _criteria_of(stats)
    if not crit:
        return None, None
    lang = ctx.lang
    stages = ctx.cfg.get("measures") or ["до", "после"]
    s0, s1 = stages[0], stages[-1]
    fig, ax = plt.subplots(figsize=(5.7, 3.7))
    xs = [0, 1]
    mks = ["o", "s", "^", "D", "v"]
    h_crit, h_grp = [], []
    for i, c in enumerate(crit):
        mk = mks[i % len(mks)]
        for g in ("ЭГ", "КГ"):
            ys, errs = [], []
            for s in (s0, s1):
                m = c["means"].get(f"{g}|{s}") or {}
                ys.append(float(m.get("M", np.nan)))
                nn = max(int(m.get("n") or 0), 1)
                errs.append(float(m.get("SD") or 0.0) / np.sqrt(nn))
            ax.errorbar(xs, ys, yerr=errs, marker=mk, color=INK,
                        linestyle="-" if g == "ЭГ" else "--",
                        markerfacecolor=INK if g == "ЭГ" else "#ffffff",
                        markeredgecolor=INK, markersize=5, capsize=2.5,
                        linewidth=1.05, elinewidth=0.7)
        h_crit.append(Line2D([], [], color=INK, marker=mk, linestyle="-", markersize=5,
                             label=_wrap(theme.label(c["ru"], c["zh"], lang, " "), 26)))
    h_grp.append(Line2D([], [], color=INK, linestyle="-", linewidth=1.4,
                        label=theme.label("ЭГ", "实验组", lang, " ")))
    h_grp.append(Line2D([], [], color=INK, linestyle="--", linewidth=1.4,
                        label=theme.label("КГ", "对照组", lang, " ")))
    ax.set_xticks(xs)
    ax.set_xticklabels([theme.label(s, STAGE_ZH.get(s, s), lang, " ") for s in (s0, s1)])
    ax.set_xlim(-0.18, 1.18)
    ax.set_ylim(1, 5)
    ax.set_yticks([1, 2, 3, 4, 5])
    ax.set_ylabel(theme.label("Средний балл критерия (1–5)", "准则平均分（1–5）", lang, " "))
    ax.grid(True, axis="y", color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    leg1 = ax.legend(handles=h_crit, loc="upper left", frameon=False, fontsize=7.8,
                     handlelength=1.8, borderaxespad=0.4)
    ax.add_artist(leg1)
    ax.legend(handles=h_grp, loc="lower right", frameon=False, fontsize=8.2,
              handlelength=2.2, borderaxespad=0.4)
    fig.tight_layout()
    return fig, ("Динамика средних значений по критериям в ЭГ и КГ от «до» к «после» (M ± SE)",
                 "实验组与对照组各准则从前测到后测的动态（M ± SE）")


def build_all(ctx, stats) -> list[dict]:
    """按顺序生成图表，返回 [{'file':..., 'caption_ru':..., 'caption_zh':...}]"""
    arrays = _arrays(ctx.cfg)
    figs = []
    plan = [
        ("01_bars", lambda: fig_bars(ctx, arrays)),
        ("02_box", lambda: fig_box(ctx, arrays)),
        ("03_dynamics", lambda: fig_lines(ctx, arrays)),
        ("04_effect", lambda: fig_effect(ctx, arrays)),
        ("05_gain_hist", lambda: fig_hist(ctx, arrays)),
        ("06_levels", lambda: fig_levels(ctx, arrays)),
        ("07_scatter", lambda: fig_scatter(ctx)),
        ("08_levels_criteria", lambda: fig_levels_criteria(ctx, stats)),
        ("09_dynamics_criteria", lambda: fig_dynamics_criteria(ctx, stats)),
    ]
    for name, fn in plan:
        try:
            res = fn()
        except Exception as e:  # 单张图失败不影响其余
            print(f"[warn] {name}: {e}")
            continue
        if not res or res[0] is None:
            continue
        fig, caps = res
        cru, czh = caps
        path = f"{ctx.dir}/fig/{name}"
        files = theme.save(fig, path)
        plt.close(fig)
        figs.append({"name": name, "file": f"{path}.png", "png": files[0],
                     "svg": f"{path}.svg", "caption_ru": cru, "caption_zh": czh})
    return figs
