# -*- coding: utf-8 -*-
"""主题与样式：S1 学术黑白（默认）、字体、语言开关、保存工具。"""
from __future__ import annotations
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import rcParams

INK = "#1a1a1a"
G1 = "#4d4d4d"
G2 = "#808080"
G3 = "#b3b3b3"
LIGHT = "#e8e8e8"
PAPER = "#ffffff"

# 黑白学术风格的填充/线型序列（靠灰度 + 纹理区分，不靠颜色）
FILLS = ["#ffffff", "#d9d9d9", "#8c8c8c", "#404040"]
HATCHES = ["", "////", "....", "xxxx"]
LINESTYLES = ["-", "--", "-.", ":"]
MARKERS = ["o", "s", "^", "D"]

LANGS = ("ru", "zh", "both")


def setup(lang: str = "both", base: int = 11) -> None:
    """设置 matplotlib 全局样式。lang: ru | zh | both。"""
    assert lang in LANGS, f"lang must be one of {LANGS}"
    serif = ["Times New Roman", "Liberation Serif", "DejaVu Serif"]
    if lang in ("zh", "both"):
        serif = ["Times New Roman", "SimSun", "Microsoft YaHei", "SimHei"]
    rcParams.update({
        "font.family": serif,
        "font.serif": serif,
        "font.size": base,
        "axes.titlesize": base + 1,
        "axes.labelsize": base,
        "xtick.labelsize": base - 1,
        "ytick.labelsize": base - 1,
        "legend.fontsize": base - 2,
        "axes.edgecolor": INK,
        "axes.linewidth": 0.9,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.facecolor": PAPER,
        "savefig.facecolor": PAPER,
        "mathtext.fontset": "stix",
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
    })


def label(ru: str, zh: str, lang: str, sep: str = " ") -> str:
    """Подпись внутри рисунка.

    Рисунок в диссертации — по-русски. Китайский ставится только при lang="zh"
    (для собственного чтения); при lang="both" подписи остаются русскими,
    а китайский идёт в подписи к рисунку (caption_zh) и в конспекте Word.
    """
    if lang == "zh":
        return zh
    return ru


def save(fig, path_noext: str, formats=("png", "svg", "pdf"), dpi: int = 300):
    """Сохранить рисунок в png/svg/pdf, вернуть список путей."""
    folder = os.path.dirname(path_noext)
    if folder:
        os.makedirs(folder, exist_ok=True)
    paths = []
    for ext in formats:
        p = f"{path_noext}.{ext}"
        kw = {"dpi": dpi} if ext == "png" else {}
        fig.savefig(p, facecolor="white", bbox_inches="tight", **kw)
        paths.append(p)
    return paths


def caption_prefix(kind: str, n, ru_title: str, zh_title: str, lang: str) -> str:
    """图注/表注：Рисунок 1 — Название / 图 1 —— 标题；both 时俄文换行中文。"""
    if kind == "fig":
        ru = f"Рисунок {n} — {ru_title}"
        zh = f"图 {n} —— {zh_title}"
    else:
        ru = f"Таблица {n} — {ru_title}"
        zh = f"表 {n} —— {zh_title}"
    if lang == "ru":
        return ru
    if lang == "zh":
        return zh
    return f"{ru}\n{zh}"
