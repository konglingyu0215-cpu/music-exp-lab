# -*- coding: utf-8 -*-
"""Три схемы: модель (по образцу с. 19 методички), логика этапов (с. 8),
сравнение групп I–IV (с. 9). Всё рисуется в сантиметрах, чтобы в Word
вставлять 1:1 без потери читаемости."""
from __future__ import annotations
import os
import re
import sys
import textwrap

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

from . import theme

INK = theme.INK
G1 = theme.G1
G2 = theme.G2
G3 = theme.G3
LIGHT = theme.LIGHT

MODEL_ZH = {
    "ЦЕЛЕВОЙ БЛОК": "目标模块",
    "КОНЦЕПТУАЛЬНЫЙ БЛОК": "概念模块",
    "АЛГОРИТМИЧЕСКИЙ БЛОК": "算法模块",
    "БЛОК ОРГАНИЗАЦИОННО-ПЕДАГОГИЧЕСКИХ УСЛОВИЙ": "组织与教学条件模块",
    "ТЕХНОЛОГИЧЕСКИЙ БЛОК": "技术模块",
    "ОЦЕНОЧНО-РЕЗУЛЬТАТИВНЫЙ БЛОК": "评价与结果模块",
}


class Cm:
    """Канва в сантиметрах: xlim/ylim = W/H, 1 unit = 1 cm."""

    def __init__(self, w_cm: float, h_cm: float):
        self.W, self.H = w_cm, h_cm
        self.fig = plt.figure(figsize=(w_cm / 2.54, h_cm / 2.54))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, w_cm)
        self.ax.set_ylim(0, h_cm)
        self.ax.axis("off")
        self.fig.canvas.draw()
        self.r = self.fig.canvas.get_renderer()

    def tw(self, s: str, fs: float) -> float:
        if not s:
            return 0.0
        t = self.ax.text(0, 0, s, fontsize=fs)
        bb = t.get_window_extent(renderer=self.r)
        t.remove()
        return bb.width / self.fig.dpi * 2.54

    def wrap(self, s: str, maxw: float, fs: float):
        lines = []
        for para in s.split("\n"):
            words = para.split()
            line = ""
            for w in words:
                cand = (line + " " + w).strip()
                if self.tw(cand, fs) <= maxw or not line:
                    line = cand
                else:
                    lines.append(line)
                    line = w
            lines.append(line)
        return lines

    def fit(self, s: str, maxw: float, maxlines: int, fs0: float, fs_min: float = 5.0):
        fs = fs0
        while fs > fs_min:
            ls = self.wrap(s, maxw, fs)
            if len(ls) <= maxlines:
                return fs, ls
            fs -= 0.25
        return fs, self.wrap(s, maxw, fs)

    def text(self, x, y, s, fs=7.4, ha="center", va="center", weight="normal",
             style="normal", color=INK, rot=0, maxw=None, maxlines=1):
        if maxw:
            fs, lines = self.fit(s, maxw, maxlines, fs)
            s = "\n".join(lines)
        return self.ax.text(x, y, s, fontsize=fs, ha=ha, va=va, fontweight=weight,
                            fontstyle=style, color=color, rotation=rot,
                            linespacing=1.45, zorder=5)

    def box(self, x, y, w, h, r=0.16, fc="white", ec=INK, lw=1.0, ls="-", z=2):
        p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                           fc=fc, ec=ec, lw=lw, linestyle=ls, zorder=z)
        self.ax.add_patch(p)
        return p

    def rect(self, x, y, w, h, fc=LIGHT, ec="none", lw=0, z=1):
        self.ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, zorder=z))

    def arrow(self, x1, y1, x2, y2, lw=0.9, style="-|>", ls="-", z=4, ms=8):
        self.ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style,
                                          mutation_scale=ms, lw=lw, color=INK,
                                          linestyle=ls, shrinkA=0, shrinkB=0, zorder=z))

    def save(self, path_noext: str, dpi=300):
        os.makedirs(os.path.dirname(path_noext) or ".", exist_ok=True)
        out = []
        for ext in ("png", "svg", "pdf"):
            p = f"{path_noext}.{ext}"
            self.fig.savefig(p, dpi=dpi, facecolor="white", bbox_inches=None)
            out.append(p)
        plt.close(self.fig)
        return out


# ---------------------------------------------------------------- модель
LAYOUT_ISSUES = []


class LayoutError(RuntimeError):
    """Текст схемы вышел за рамку блока."""


def _renderer(ax):
    """Один фиксированный рендерер на фигуру: dpi 300, canvas.draw() ровно один раз."""
    fig = ax.figure
    if abs(fig.dpi - 300) > 1e-6:
        fig.set_dpi(300)
    if not getattr(fig, "_mxl_drawn", False):
        fig.canvas.draw()
        fig._mxl_drawn = True
    return fig.canvas.get_renderer()


def _px_to_cm(ax, w_px: float, h_px: float) -> tuple:
    inv = ax.figure.dpi_scale_trans.inverted()
    w_in, h_in = inv.transform((w_px, h_px))
    return abs(w_in) * 2.54, abs(h_in) * 2.54


def _text_cm(ax, s: str, fs: float, weight: str = "normal") -> tuple:
    """Габариты текста в см в той же системе координат, что и рисование."""
    t = ax.text(0, 0, s, fontsize=fs, fontweight=weight,
                ha="left", va="bottom", linespacing=1.45, alpha=0.0,
                transform=ax.transData)
    bb = t.get_window_extent(renderer=_renderer(ax))
    t.remove()
    return _px_to_cm(ax, bb.width, bb.height)


def _cm(ax, s: str, fs: float, weight: str = "normal") -> tuple:
    return _text_cm(ax, s, fs, weight)


def _block_cm(ax, lines, fs: float, weight: str = "normal") -> tuple:
    return _text_cm(ax, "\n".join(lines), fs, weight)


def _wrap(ax, text: str, maxw: float, fs: float) -> list:
    lines = []
    for para in str(text or "").split("\n"):
        line = ""
        for word in para.split():
            cand = (line + " " + word).strip()
            if not line or _cm(ax, cand, fs)[0] <= maxw + 1e-9:
                line = cand
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines or [""]


MID_TAIL_MARKERS = ("на основе", "в соответствии", "с целью", "на материале", "путём", "путем")


def _middle_lines(ax, txt, maxw, maxh, max_lines, fs):
    """Эллипсис в середине: голова + «…» + смысловой хвост (на основе …)."""
    low = txt.lower()
    pos = -1
    for m in MID_TAIL_MARKERS:
        p = low.rfind(m)
        if p > pos:
            pos = p
    if pos <= 0:
        return None
    head = txt[:pos].strip()
    tail = txt[pos:].strip()
    words = head.split()
    for k in range(len(words), 0, -1):
        cand = " ".join(words[:k]) + " … " + tail
        lines = _wrap(ax, cand, maxw, fs)
        bw, bh = _block_cm(ax, lines, fs)
        if len(lines) <= max_lines and bw <= maxw + 1e-9 and bh <= maxh + 1e-9:
            return lines
    return None


SERVICE_TAIL_WORDS = frozenset("""
    на в во с со по для и или а но о об от до из к ко при без над под за про
    через между что чтобы как
""".split())
SERVICE_TAIL_PHRASES = (
    ("на", "основе"), ("в", "соответствии"), ("в", "виде"), ("с", "целью"),
    ("в", "процессе"), ("на", "базе"), ("в", "результате"), ("не", "только"),
)


def trim_tail(text: str) -> str:
    """Убирает с конца служебные слова/обороты: «…флейте на основе» → «…флейте»."""
    words = str(text or "").rstrip(" ,;:.—-").split()
    changed = True
    while words and changed:
        changed = False
        low = [w.lower().strip("«»,;:.") for w in words]
        for ph in SERVICE_TAIL_PHRASES:
            if len(words) >= len(ph) and tuple(low[-len(ph):]) == ph:
                words = words[:-len(ph)]
                changed = True
                break
        if changed:
            continue
        if low and low[-1] in SERVICE_TAIL_WORDS and len(words) > 1:
            words = words[:-1]
            changed = True
    return " ".join(words).rstrip(" ,;:.—-")


def fit_text(ax, box, text, max_lines, start_pt, min_pt=6.0, name="", ellipsis="tail"):
    """Перенос по словам + уменьшение кегля + «…» по границе слова.

    box = (x, y, w, h) в сантиметрах. Текст считается «влезшим», если
    ширина ≤ w − 0,04 см и высота ≤ h − 0,02 см (допуск против плавания
    метрик на границе). Возвращает (lines, size, info); при невозможности
    уложить текст даже «…» при min_pt поднимает LayoutError.
    """
    x, y, w, h = box
    maxw = max(0.8, w - 0.04)
    maxh = max(0.2, h - 0.02)
    txt = "\n".join(re.sub(r"\s+", " ", p).strip()
                     for p in str(text or "").split("\n")).strip()
    if not txt:
        return [""], float(start_pt), {"lost": False, "text": txt}

    sizes = []
    pt = float(start_pt)
    while pt >= float(min_pt) - 1e-9:
        sizes.append(round(pt, 2))
        pt = round(pt - 0.2, 2)
    for fs in sizes:
        lines = _wrap(ax, txt, maxw, fs)
        if lines == [""]:
            return lines, fs, {"lost": False, "text": txt}
        bw, bh = _block_cm(ax, lines, fs)
        if len(lines) <= max_lines and bh <= maxh + 1e-9 and bw <= maxw + 1e-9:
            return lines, fs, {"lost": False, "text": txt}

    fs = float(min_pt)
    if ellipsis == "middle":
        mid = _middle_lines(ax, txt, maxw, maxh, max_lines, fs)
        if mid is not None:
            return mid, fs, {"lost": True, "text": txt, "mode": "middle"}
    lines = _wrap(ax, txt, maxw, fs)
    keep = list(lines[:max_lines]) or [""]
    while len(keep) > 1 and _block_cm(ax, keep, fs)[1] > maxh + 1e-9:
        keep.pop()
    while keep:
        last = keep[-1]
        while last and _cm(ax, last + " …", fs)[0] > maxw + 1e-9:
            last = last.rsplit(" ", 1)[0] if " " in last else ""
        last = trim_tail(last)
        if last:
            keep[-1] = last
            break
        if len(keep) == 1:
            keep = [""]
            break
        keep.pop()
    if not keep or not keep[-1].strip():
        if _cm(ax, "…", fs)[0] > maxw + 1e-9:
            raise LayoutError(f"блок «{name or txt[:30]}»: даже «…» не помещается при {fs} pt")
        keep = ["…"]
    else:
        keep[-1] = (keep[-1] + " …").strip()
    bw, bh = _block_cm(ax, keep, fs)
    if len(keep) > max_lines or bw > maxw + 1e-9 or bh > maxh + 1e-9:
        raise LayoutError(
            f"блок «{name or txt[:30]}»: текст не помещается в рамку даже при {fs} pt")
    return keep, fs, {"lost": True, "text": txt}


def _verify(ax, checks, contained=()):
    r = _renderer(ax)
    inv = ax.transData.inverted()
    tol = 0.05
    for name, artist, (x, y, w, h) in checks:
        bb = artist.get_window_extent(renderer=r)
        (x0, y0), (x1, y1) = inv.transform([[bb.x0, bb.y0], [bb.x1, bb.y1]])
        if x0 < x - tol or y0 < y - tol or x1 > x + w + tol or y1 > y + h + tol:
            raise LayoutError(
                f"блок «{name}»: текст выходит за рамку "
                f"(текст {x0:.2f}–{x1:.2f} × {y0:.2f}–{y1:.2f} см, "
                f"рамка {x:.2f}–{x + w:.2f} × {y:.2f}–{y + h:.2f} см)")
        txt = (artist.get_text() or "").replace("\n", " ").rstrip()
        if txt.endswith("…"):
            body = txt[:-1].rstrip()
            parts = [w.lower().strip("«»,;:.") for w in body.split()]
            tail = parts[-1] if parts else ""
            pair = tuple(parts[-2:]) if len(parts) >= 2 else ()
            if tail in SERVICE_TAIL_WORDS or pair in SERVICE_TAIL_PHRASES:
                raise LayoutError(
                    f"блок «{name}»: обрезка «…» после служебного слова «{tail}»")
    for inner_name, (ix, iy, iw, ih), outer_name, (ox, oy, ow, oh) in contained:
        gaps = (ix - ox, iy - oy, (ox + ow) - (ix + iw), (oy + oh) - (iy + ih))
        if min(gaps) < 0.08 - 1e-9:
            raise LayoutError(
                f"«{inner_name}» выходит за «{outer_name}»: зазоры "
                f"{gaps[0]:.2f}/{gaps[1]:.2f}/{gaps[2]:.2f}/{gaps[3]:.2f} см (нужно ≥ 0,08)")


def build_model(model: dict, out: str, lang: str = "both",
                W: float = 16.5, H: float = 21.2):
    """Схема педагогической модели: 6 блоков сверху вниз со стрелками.

    model: {"blocks": [ {id, type, title, ...}, ... ]} — структура из model.json.
    """
    theme.setup(lang)
    LAYOUT_ISSUES.clear()
    blocks = {b.get("type") or b["id"]: b for b in model["blocks"]}
    c = Cm(W, H)
    M = 0.22
    inner = W - 2 * M
    x_mid = W / 2
    BAND = 0.58
    GAP = 0.55
    checks = []
    contained = []

    def place(name, box, text, fs, maxlines, weight="normal",
              ha="center", va="center", color=INK, ellipsis="tail"):
        x, y, w, h = box
        lines, size, info = fit_text(c.ax, box, text, maxlines, fs, 6.0, name=name,
                                     ellipsis=ellipsis)
        if info["lost"]:
            LAYOUT_ISSUES.append({"block": name, "text": info["text"], "size": size,
                                  "mode": info.get("mode", "tail")})
            print(f"[схема] {name}: текст сокращён «…» при {size} pt", file=sys.stderr)
        if ha == "center":
            tx = x + w / 2
        elif ha == "left":
            tx = x + 0.12
        else:
            tx = x + w - 0.12
        if va == "center":
            ty = y + h / 2
        elif va == "top":
            ty = y + h - 0.10
        else:
            ty = y + 0.10
        art = c.ax.text(tx, ty, "\n".join(lines), fontsize=size, ha=ha, va=va,
                        fontweight=weight, color=color, linespacing=1.45, zorder=5)
        checks.append((name, art, box))
        return art, size

    def head(b, top, h):
        c.rect(M + 0.02, top - BAND, inner - 0.04, BAND, fc=LIGHT, z=3)
        t = MODEL_ZH.get(b["title"], b["title"]) if lang == "zh" else b["title"]
        place("заголовок " + b["title"], (M, top - BAND, inner, BAND), t, 8.2, 1, weight="bold")
        c.box(M, top - h, inner, h, r=0.09, fc="none", ec=INK, lw=1.15, z=4)
        return top - BAND

    def connector(top):
        """Стрелка из зазора между блоками: не задевает заголовок блока."""
        c.arrow(x_mid, top + GAP - 0.04, x_mid, top + 0.06, lw=0.9)

    top = H - M
    last_y = None

    # 1 goal ------------------------------------------------------------
    b = blocks["goal"]; h = 3.30
    yc = head(b, top, h)
    sources = list(b.get("sources") or [])
    if len(sources) != 3:
        sources = ["Социальный заказ", "ФГОС ВО", "Профессиональный стандарт «Педагог»"]
    n = len(sources); gap = 0.26
    bw = (inner - 0.6 - gap * (n - 1)) / n
    for i, src in enumerate(sources):
        bx = M + 0.3 + i * (bw + gap)
        c.box(bx, yc - 1.30, bw, 1.08, fc="white", lw=0.9)
        place("источник %d" % (i + 1), (bx, yc - 1.30, bw, 1.08), src, 6.8, 2)
    c.box(M + 0.3, yc - 2.66, inner - 0.6, 1.22, fc="white", lw=0.9)
    place("цель", (M + 0.3, yc - 2.66, inner - 0.6, 1.22), b["goal"], 8.2, 2,
          ellipsis="middle")
    top -= h + GAP

    # 2 concept ---------------------------------------------------------
    b = blocks["concept"]; h = 2.95
    yc = head(b, top, h)
    connector(top)
    colw = (inner - 0.9) / 2
    for i, (ttl, lines) in enumerate(((b["left_title"], b["left_lines"]),
                                     (b["right_title"], b["right_lines"]))):
        bx = M + 0.3 + i * (colw + 0.3)
        c.box(bx, yc - 2.20, colw, 2.08, fc="white", lw=0.9, r=0.08)
        c.box(bx + 0.06, yc - 0.46, colw - 0.12, 0.34, r=0.05, fc=LIGHT, ec=G2, lw=0.55, z=3)
        place("подзаголовок %d" % (i + 1), (bx + 0.06, yc - 0.46, colw - 0.12, 0.34), ttl, 6.5, 1, weight="bold")
        txt = "\n".join(lines)
        place("содержание %d" % (i + 1), (bx, yc - 2.14, colw, 1.60), txt, 6.1, 5, ha="left", va="top")
    top -= h + GAP

    # 3 algorithm -------------------------------------------------------
    b = blocks["steps_loop"]; h = 2.62
    yc = head(b, top, h)
    connector(top)
    steps = list(b["steps"])[:4]; n = len(steps); gap = 0.24
    sw = (inner - 0.6 - gap * (n - 1)) / n
    for i, s_ in enumerate(steps):
        sx = M + 0.3 + i * (sw + gap)
        c.box(sx, yc - 1.00, sw, 0.84, fc="white", lw=0.9)
        place("шаг %d" % (i + 1), (sx, yc - 1.00, sw, 0.84), s_, 6.2, 2)
        if i < n - 1:
            c.arrow(sx + sw + 0.015, yc - 0.58, sx + sw + gap - 0.015, yc - 0.58, ms=6)
    strip_box = (M + 0.3, yc - 1.92, inner - 0.6, 0.50)   # зазор 0,12 см до низа блока
    c.box(*strip_box, r=0.1, fc=LIGHT, ec=G2, lw=0.65)
    place("петля", strip_box, b["loop_label"], 6.7, 1, weight="bold")
    contained.append(("петля", strip_box, "алгоритмический блок",
                      (M, yc - 2.04, inner, h)))
    lx = M + 0.3 + 0.30
    c.ax.plot([lx + 0.42, lx], [yc - 1.67, yc - 1.67], lw=0.6, ls="--", color=G1, zorder=3)
    c.arrow(lx, yc - 1.67, lx, yc - 1.08, lw=0.6, ls="--", ms=4)
    top -= h + GAP

    # 4 conditions ------------------------------------------------------
    b = blocks["items"]; h = 2.20
    yc = head(b, top, h)
    connector(top)
    items = list(b["items"])[:3]; m = len(items); gap = 0.24
    iw = (inner - 0.6 - gap * (m - 1)) / m
    for i, s_ in enumerate(items):
        ix = M + 0.3 + i * (iw + gap)
        c.box(ix, yc - 1.52, iw, 1.28, fc="white", lw=0.9)
        place("условие %d" % (i + 1), (ix, yc - 1.52, iw, 1.28), s_, 6.1, 4)
    top -= h + GAP

    # 5 technology ------------------------------------------------------
    b = blocks["table"]; rows = list(b["rows"])[:4]
    rh = 0.60
    h = BAND + 0.10 + rh * len(rows) + 0.10
    yc = head(b, top, h)
    connector(top)
    kw = 2.15
    for i, r in enumerate(rows):
        ry = yc - 0.08 - (i + 1) * rh
        c.ax.plot([M + 0.26, M + 0.26 + inner - 0.52], [ry + rh, ry + rh],
                  lw=0.45, color=G2, zorder=3)
        c.ax.plot([M + 0.26 + kw, M + 0.26 + kw], [ry, ry + rh], lw=0.45, color=G2, zorder=3)
        place("строка %d" % (i + 1), (M + 0.26, ry, kw, rh), r[0], 6.5, 1, ha="left", weight="bold")
        place("строка %d текст" % (i + 1), (M + 0.26 + kw, ry, inner - kw - 0.52, rh), r[1], 6.0, 2, ha="left")
    top -= h + GAP

    # 6 result ----------------------------------------------------------
    b = blocks["result"]; h = 3.12
    yc = head(b, top, h)
    connector(top)
    c.box(M + 0.3, yc - 0.86, inner - 0.6, 0.68, fc="white", lw=0.9)
    place("диагностика", (M + 0.3, yc - 0.86, inner - 0.6, 0.68), b["diagnostic"], 6.1, 2)
    half = (inner - 0.86) / 2
    c.box(M + 0.3, yc - 1.60, half, 0.60, fc="white", lw=0.9)
    place("критерии", (M + 0.3, yc - 1.60, half, 0.60), b["criteria"], 6.1, 2)
    c.box(M + 0.3 + half + 0.26, yc - 1.60, half, 0.60, fc="white", lw=0.9)
    place("уровни", (M + 0.3 + half + 0.26, yc - 1.60, half, 0.60), b["levels"], 6.1, 2)
    c.box(M + 0.3, yc - 2.38, inner - 0.6, 0.58, r=0.1, fc=LIGHT, ec=G2, lw=0.65)
    place("результат", (M + 0.3, yc - 2.38, inner - 0.6, 0.58), b["result"], 6.3, 2, weight="bold")

    _verify(c.ax, checks, contained)
    return c.save(out)


# ---------------------------------------------------------------- схема этапов
def build_flow(out: str, lang: str = "both", W: float = 15.6, H: float = 5.15,
               stages=("Констатирующий", "Формирующий", "Контрольный"),
               subs=("замер «до»", "воздействие", "замер «после»"),
               eg="ЭГ: замер", cg="КГ: замер",
               eg2="ЭГ: авторская программа", cg2="КГ: традиционные занятия",
               foot="проверка равенства «до» → доказательство сдвига «после»"):
    theme.setup(lang)
    c = Cm(W, H)
    margin, gapc = 0.4, 0.5
    colw = (W - 2 * margin - 2 * gapc) / 3
    xs = [margin + i * (colw + gapc) for i in range(3)]
    top = H - 0.3
    hh = 0.85
    for i, s_ in enumerate(stages):
        c.box(xs[i], top - hh, colw, hh, r=0.1, fc=LIGHT, lw=1.05)
        c.text(xs[i] + colw / 2, top - hh / 2, s_, fs=7.8, weight="bold", maxw=colw - 0.3)
    for i, s_ in enumerate(subs):
        c.text(xs[i] + colw / 2, top - hh - 0.32, s_, fs=6.8, color=G1)
    rh = 0.92
    y1 = top - hh - 1.55
    y2 = y1 - rh - 0.45
    for r, (l, m, rr) in enumerate(((eg, eg2, eg), (cg, cg2, cg))):
        yy = y1 if r == 0 else y2
        for i, s_ in enumerate((l, m, rr)):
            c.box(xs[i], yy, colw, rh, r=0.1, fc="white" if r == 0 else LIGHT, lw=0.95)
            c.text(xs[i] + colw / 2, yy + rh / 2, s_, fs=6.7, maxw=colw - 0.28, maxlines=2)
            if i < 2:
                c.arrow(xs[i] + colw + 0.04, yy + rh / 2, xs[i + 1] - 0.04, yy + rh / 2, ms=8)
    c.text(W / 2, 0.42, foot, fs=6.6, color=G1, maxw=W - 2 * margin - 0.2, maxlines=2)
    return c.save(out)


# ---------------------------------------------------------------- сравнение I–IV
def build_comparison(out: str, lang: str = "both", W: float = 15.6, H: float = 9.3):
    """Схема по с. 9: I/II — сравнение групп, III/IV — «до/после» внутри группы."""
    theme.setup(lang)
    c = Cm(W, H)
    bw, bh = 4.6, 1.40
    x1, x2 = 0.90, W - 0.90 - bw
    y_top = H - 1.35 - bh
    y_bot = 1.55
    a = "Экспериментальная\nгруппа" if lang != "zh" else "实验组"
    b = "Контрольная\nгруппа" if lang != "zh" else "对照组"
    for (x, y, s_) in ((x1, y_top, a), (x2, y_top, a), (x1, y_bot, b), (x2, y_bot, b)):
        c.box(x, y, bw, bh, r=0.1, fc="white", lw=1.05)
        c.text(x + bw / 2, y + bh / 2, s_, fs=7.3, maxw=bw - 0.3)
    gc = (x1 + bw + x2) / 2
    # сплошные стрелки — методики
    c.arrow(x1 + bw + 0.14, y_top + bh / 2, x2 - 0.14, y_top + bh / 2, lw=1.0)
    c.text(gc, y_top + bh / 2 + 0.34, "экспериментальная методика"
           if lang != "zh" else "实验教学法", fs=6.4, maxw=x2 - x1 - bw - 0.4)
    c.arrow(x1 + bw + 0.14, y_bot + bh / 2, x2 - 0.14, y_bot + bh / 2, lw=1.0)
    c.text(gc, y_bot + bh / 2 - 0.36, "традиционная методика"
           if lang != "zh" else "传统教学法", fs=6.4, maxw=x2 - x1 - bw - 0.4)
    xm1, xm2 = x1 + bw / 2, x2 + bw / 2
    # I / II — сравнение групп (вертикали внутри колонок)
    c.arrow(xm1, y_top - 0.06, xm1, y_bot + bh + 0.06, ls="--", ms=6, lw=0.75)
    c.text(xm1 - 0.36, (y_top + y_bot + bh) / 2, "I", fs=8.0, weight="bold")
    c.arrow(xm2, y_bot + bh + 0.06, xm2, y_top - 0.06, ls="--", ms=6, lw=0.75)
    c.text(xm2 + 0.36, (y_top + y_bot + bh) / 2, "II", fs=8.0, weight="bold")
    # III / IV — «до» и «после» внутри группы (над верхним и под нижним рядом)
    y3 = y_top + bh + 0.62
    for xx in (xm1, xm2):
        c.ax.plot([xx, xx], [y3, y_top + bh + 0.06], lw=0.7, ls="--", color=INK, zorder=3)
    c.arrow(xm1, y3, xm2, y3, ls="--", ms=7, lw=0.85, style="<|-|>")
    c.text(gc, y3 + 0.28, "III", fs=8.0, weight="bold")
    y4 = y_bot - 0.62
    for xx in (xm1, xm2):
        c.ax.plot([xx, xx], [y4, y_bot - 0.06], lw=0.7, ls="--", color=INK, zorder=3)
    c.arrow(xm1, y4, xm2, y4, ls="--", ms=7, lw=0.85, style="<|-|>")
    c.text(gc, y4 - 0.26, "IV", fs=8.0, weight="bold")
    return c.save(out)
