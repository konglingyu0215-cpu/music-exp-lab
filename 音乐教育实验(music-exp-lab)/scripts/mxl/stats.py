# -*- coding: utf-8 -*-
"""统计：描述统计、正态性、选择检验、效应量、报告表。

原则（与 РГПУ методичка 一致）：
- 先看分布（Shapiro–Wilk），再看方差齐性（Levene），再选参数/非参数检验；
- 独立样本：t-Стьюдент / U-Манна–Уитни；配对样本：t-парный / T-Уилкоксон；
- 5-балльная шкала — по сути порядковая, поэтому непараметрика здесь норма, а не «костыль»；
- 报告里必须写：n, M±SD (или Me [Q1; Q3]), статистика, p, размер эффекта.
"""
from __future__ import annotations
import json
import math

import numpy as np
from scipy import stats as st

ALPHA = 0.05


def _describe(x: np.ndarray) -> dict:
    x = np.asarray([v for v in x if v is not None], dtype=float)
    if x.size == 0:
        return {"n": 0, "M": None, "SD": None, "Me": None, "Q1": None, "Q3": None}
    return {
        "n": int(x.size),
        "M": round(float(x.mean()), 2),
        "SD": round(float(x.std(ddof=1)), 2) if x.size > 1 else 0.0,
        "Me": round(float(np.median(x)), 2),
        "Q1": round(float(np.percentile(x, 25)), 2),
        "Q3": round(float(np.percentile(x, 75)), 2),
    }


def _d_ind(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return float("nan")
    sa, sb = a.var(ddof=1), b.var(ddof=1)
    sp = math.sqrt(((na - 1) * sa + (nb - 1) * sb) / (na + nb - 2))
    return float((a.mean() - b.mean()) / sp) if sp > 0 else float("nan")


def _d_paired(diff: np.ndarray) -> float:
    if len(diff) < 2 or diff.std(ddof=1) == 0:
        return float("nan")
    return float(diff.mean() / diff.std(ddof=1))


def _r_from_p(p: float, n: int) -> float:
    if not (0 < p <= 1) or n <= 1:
        return float("nan")
    z = abs(st.norm.ppf(p / 2))
    return round(float(z / math.sqrt(n)), 3)


def _welch_df(a: np.ndarray, b: np.ndarray) -> float:
    """Степени свободы Уэлча–Саттертуэйта для t-критерия с неравными дисперсиями."""
    va, vb = a.var(ddof=1), b.var(ddof=1)
    na, nb = len(a), len(b)
    num = (va / na + vb / nb) ** 2
    den = (va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1)
    return round(num / den, 1) if den else float(na + nb - 2)


def _independent(a: np.ndarray, b: np.ndarray, nonparam: bool) -> dict:
    """a — ЭГ, b — КГ (или наоборот); авто-выбор t / U."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    res = {"test": "", "stat": None, "p": None, "df": None,
           "effect": None, "effect_name": ""}
    if len(a) < 2 or len(b) < 2:
        res["test"] = "n слишком мал"
        return res
    normal = True
    if min(len(a), len(b)) >= 3:
        normal = st.shapiro(a).pvalue > ALPHA and st.shapiro(b).pvalue > ALPHA
    lev = st.levene(a, b).pvalue if min(len(a), len(b)) >= 2 else 1.0
    if nonparam or not normal:
        u, p = st.mannwhitneyu(a, b, alternative="two-sided")
        res.update(test="U-Манна–Уитни", stat=round(float(u), 1), p=round(float(p), 4))
        res["effect"] = _r_from_p(float(p), len(a) + len(b))
        res["effect_name"] = "r"
    else:
        r = st.ttest_ind(a, b, equal_var=(lev > ALPHA))
        df = len(a) + len(b) - 2 if lev > ALPHA else _welch_df(a, b)
        res.update(test="t-Стьюдент" + ("" if lev > ALPHA else " (Уэлч)"),
                   stat=round(float(r.statistic), 3), p=round(float(r.pvalue), 4),
                   df=int(df))
        res["effect"] = round(_d_ind(a, b), 2)
        res["effect_name"] = "d"
    return res


def _paired(a: np.ndarray, b: np.ndarray, nonparam: bool) -> dict:
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    m = ~(np.isnan(a) | np.isnan(b))
    a, b = a[m], b[m]
    res = {"test": "", "stat": None, "p": None, "df": None,
           "effect": None, "effect_name": ""}
    if len(a) < 3:
        res["test"] = "n слишком мал"
        return res
    diff = b - a
    normal = st.shapiro(diff).pvalue > ALPHA if diff.std(ddof=1) > 0 else True
    if nonparam or not normal:
        try:
            w, p = st.wilcoxon(a, b)
            res.update(test="T-Уилкоксон", stat=round(float(w), 1), p=round(float(p), 4))
            res["effect"] = _r_from_p(float(p), len(a))
            res["effect_name"] = "r"
        except ValueError:
            res["test"] = "нет различий"
    else:
        r = st.ttest_rel(a, b)
        res.update(test="t-парный", stat=round(float(r.statistic), 3),
                   p=round(float(r.pvalue), 4), df=len(a) - 1)
        res["effect"] = round(_d_paired(diff), 2)
        res["effect_name"] = "d"
    return res


def _verdict(p: float | None, alpha: float = ALPHA) -> str:
    if p is None:
        return "—"
    return "значимо" if p < alpha else "незначимо"


# ---------------------------------------------------------------- уровни по критериям
def _criteria_scores(cfg: dict) -> dict:
    """Участник → {группа, {замер: {критерий: средний балл, «ИТОГО»: средний балл}}}."""
    from . import project
    crit = project.normalise_criteria(cfg)
    by_crit = {it["key"]: it["indicators"] for it in crit["items"]}
    ppl: dict[str, dict] = {}
    for r in cfg["_rows"]:
        rec = ppl.setdefault(r["id"], {"group": r["group"], "stages": {}})
        rec["group"] = r["group"]
        rec["stages"][r["stage"]] = r["values"]
    out = {}
    for pid, rec in ppl.items():
        scores = {}
        for stage, vals in rec["stages"].items():
            per = {}
            for ckey, ks in by_crit.items():
                vv = [vals.get(k) for k in ks if vals.get(k) is not None]
                if vv:
                    per[ckey] = float(np.mean(vv))
            allv = [v for v in vals.values() if v is not None]
            if allv:
                per["ИТОГО / 总分"] = float(np.mean(allv))
            scores[stage] = per
        out[pid] = {"group": rec["group"], "scores": scores}
    return out


def _phi_star(n1: int, k1: int, n2: int, k2: int) -> dict:
    """φ*-угловое преобразование Фишера для сравнения двух долей (независимые выборки)."""
    res = {"p1": None, "p2": None, "stat": None, "p": None}
    if n1 == 0 or n2 == 0:
        return res
    p1, p2 = k1 / n1, k2 / n2
    phi1 = 2.0 * math.asin(math.sqrt(p1))
    phi2 = 2.0 * math.asin(math.sqrt(p2))
    stat = (phi1 - phi2) * math.sqrt(n1 * n2 / (n1 + n2))
    p = 2.0 * (1.0 - float(st.norm.cdf(abs(stat))))
    res.update(p1=round(p1, 4), p2=round(p2, 4), stat=round(stat, 2), p=round(p, 4))
    return res


def _chi2_levels(a: dict, b: dict, levels: list) -> dict:
    """χ² Пирсона для таблицы «уровни × группы» (3×2)."""
    res = {"stat": None, "p": None, "dof": None, "V": None,
           "expected_min": None, "valid": False}
    ka = [lv["key"] for lv in levels if a[lv["key"]]["n"] + b[lv["key"]]["n"] > 0]
    if len(ka) < 2:
        return res
    tab = [[a[k]["n"] for k in ka], [b[k]["n"] for k in ka]]
    if sum(tab[0]) == 0 or sum(tab[1]) == 0:
        return res
    try:
        chi2, p, dof, exp = st.chi2_contingency(tab, correction=False)
    except ValueError:
        return res
    n = sum(tab[0]) + sum(tab[1])
    v = math.sqrt(chi2 / (n * (min(len(tab), len(ka)) - 1))) if n and min(len(tab), len(ka)) > 1 else None
    res.update(stat=round(float(chi2), 2), p=round(float(p), 4), dof=int(dof),
               V=round(float(v), 2) if v is not None else None,
               expected_min=round(float(exp.min()), 2),
               valid=bool(exp.min() >= 5))
    return res


def _fisher_share(hi1: int, n1: int, hi2: int, n2: int) -> float | None:
    """Точный критерий Фишера для доли «высокого» уровня (2×2) — перекрёстная проверка."""
    try:
        _, p = st.fisher_exact([[hi1, n1 - hi1], [hi2, n2 - hi2]])
    except ValueError:
        return None
    return round(float(p), 4)


def _mcnemar(pairs: list[tuple[bool, bool]]) -> dict:
    """Мак-Немар для связанных долей (был/стал «высокий»)."""
    b = sum(1 for x, y in pairs if x and not y)
    c = sum(1 for x, y in pairs if not x and y)
    if b + c == 0:
        return {"b": b, "c": c, "p": 1.0, "direction": "—"}
    p = float(st.binomtest(c, b + c, 0.5).pvalue)
    direction = "рост" if c > b else ("снижение" if b > c else "без сдвига")
    return {"b": b, "c": c, "p": round(p, 4), "direction": direction}


def sup_level(dist_row: dict, levels: list) -> float | None:
    """СУП = (a + 2b + 3c)/100, где a, b, c — доли уровней в % (1282, с. 161)."""
    if not dist_row:
        return None
    w = {"low": 1, "medium": 2, "high": 3}
    total = 0.0
    for i, lv in enumerate(levels):
        cell = dist_row.get(lv["key"]) or {}
        total += float(cell.get("pct", 0.0)) * w.get(lv["key"], i + 1)
    return round(total / 100.0, 2)


def levels_analysis(cfg: dict, include_phi: bool = False) -> dict:
    """Распределение по уровням для каждого критерия и сравнение долей."""
    from . import project
    crit = project.normalise_criteria(cfg)
    levels = crit["levels"]
    ppl = _criteria_scores(cfg)
    stages = cfg.get("measures") or ["до", "после"]
    s0, s1 = stages[0], stages[-1]
    groups = ("ЭГ", "КГ")

    order = [(it["key"], it["ru"], it["zh"]) for it in crit["items"]]
    order.append(("ИТОГО / 总分", "Интегральный балл", "综合分"))

    out = {"levels": levels, "levels_text": project.levels_text(levels),
           "criteria": []}
    for ckey, cru, czh in order:
        means, dist = {}, {}
        for g in groups:
            for s in stages:
                vals = [p["scores"].get(s, {}).get(ckey) for p in ppl.values()
                        if p["group"] == g]
                vals = [v for v in vals if v is not None]
                d = _describe(np.array(vals, float))
                if d["n"]:
                    d["SE"] = round(d["SD"] / math.sqrt(d["n"]), 2)
                else:
                    d["SE"] = None
                means[f"{g}|{s}"] = d
                cnt = {lv["key"]: 0 for lv in levels}
                for v in vals:
                    lv = project.level_of(v, levels)
                    cnt[lv["key"]] += 1
                n = len(vals)
                dist[f"{g}|{s}"] = {
                    lv["key"]: {"n": cnt[lv["key"]],
                                "pct": round(100.0 * cnt[lv["key"]] / n, 1) if n else 0.0}
                    for lv in levels}

        # СУП = (a + 2b + 3c)/100 — среднеуровневый показатель (школа Герцена)
        sup = {f"{g}|{s}": sup_level(dist[f"{g}|{s}"], levels)
               for g in groups for s in stages}
        gain = {g: (round((sup[f"{g}|{s1}"] or 0) - (sup[f"{g}|{s0}"] or 0), 2)
                    if sup[f"{g}|{s1}"] is not None and sup[f"{g}|{s0}"] is not None
                    else None) for g in groups}

        tests = {}
        for tag, name in ((s0, "init"), (s1, "fin")):
            a, b = dist[f"ЭГ|{tag}"], dist[f"КГ|{tag}"]
            hi = levels[-1]["key"]
            n_eg, n_cg = means[f"ЭГ|{tag}"]["n"], means[f"КГ|{tag}"]["n"]
            phi = None
            if include_phi:
                phi = _phi_star(n_eg, a[hi]["n"], n_cg, b[hi]["n"])
                phi["fisher_p"] = _fisher_share(a[hi]["n"], n_eg, b[hi]["n"], n_cg)
            tests[name] = {"phi": phi, "chi2": _chi2_levels(a, b, levels)}

        mcn = {}
        for g in groups:
            pairs = []
            for p in ppl.values():
                if p["group"] != g:
                    continue
                v0 = p["scores"].get(s0, {}).get(ckey)
                v1 = p["scores"].get(s1, {}).get(ckey)
                if v0 is None or v1 is None:
                    continue
                pairs.append((project.level_of(v0, levels)["key"] == levels[-1]["key"],
                              project.level_of(v1, levels)["key"] == levels[-1]["key"]))
            mcn[g] = _mcnemar(pairs)
        tests["mcnemar"] = mcn

        item = {"key": ckey, "ru": cru, "zh": czh,
                "indicators": next((it["indicators"] for it in crit["items"]
                                    if it["key"] == ckey), []),
                "means": means, "dist": dist, "sup": sup, "gain": gain,
                "tests": tests,
                "summary_ru": _level_summary(cru, levels, means, dist, sup,
                                             tests, s0, s1)}
        out["criteria"].append(item)
    return out


def _pr(p: float | None, nd: int = 3) -> str:
    if p is None:
        return "p = —"
    if p < 0.001:
        return "p < 0,001"
    return f"p = {p:.{nd}f}".replace(".", ",")


def _num(x, nd: int = 1) -> str:
    if x is None:
        return "—"
    return f"{float(x):.{nd}f}".replace(".", ",")


def _level_summary(ru: str, levels: list, means: dict, dist: dict, sup: dict,
                   tests: dict, s0: str, s1: str) -> str:
    hi = levels[-1]["key"]
    e0, e1 = dist[f"ЭГ|{s0}"], dist[f"ЭГ|{s1}"]
    c0, c1 = dist[f"КГ|{s0}"], dist[f"КГ|{s1}"]
    m0, m1 = means[f"ЭГ|{s0}"], means[f"ЭГ|{s1}"]
    fin = tests.get("fin") or {}
    phi = fin.get("phi") or {}
    chi = fin.get("chi2") or {}
    parts = [f"{ru}: высокий уровень — ЭГ {_num(e0[hi]['pct'])} % → {_num(e1[hi]['pct'])} %, "
             f"КГ {_num(c0[hi]['pct'])} % → {_num(c1[hi]['pct'])} %"]
    if m0.get("M") is not None and m1.get("M") is not None:
        parts.append(f"средний балл в ЭГ {_num(m0['M'], 2)} → {_num(m1['M'], 2)}")
    if sup.get(f"ЭГ|{s1}") is not None:
        parts.append(f"СУП: ЭГ {_num(sup[f'ЭГ|{s0}'], 2)} → {_num(sup[f'ЭГ|{s1}'], 2)}, "
                     f"КГ {_num(sup[f'КГ|{s0}'], 2)} → {_num(sup[f'КГ|{s1}'], 2)}")
    if chi.get("stat") is not None:
        mark = "" if chi.get("valid") else ", ожидаемые частоты < 5"
        parts.append(f"χ² = {_num(chi['stat'], 2)} ({_pr(chi['p'])}{mark})")
    if phi.get("stat") is not None:
        parts.append(f"φ* = {_num(phi['stat'], 2)} ({_pr(phi['p'])})")
    return "; ".join(parts) + "."


def analyse(cfg: dict, force_nonparam: bool = False, include_phi: bool = False) -> dict:
    keys = cfg["_keys"]
    inds = {i["key"]: i for i in cfg["indicators"]}
    rows = cfg["_rows"]

    # 组织数据：data[group][stage][indicator] -> np.array
    data: dict[str, dict[str, dict[str, list]]] = {}
    ids: dict[str, set] = {}
    for r in rows:
        data.setdefault(r["group"], {}).setdefault(r["stage"], {}).setdefault("_ids", []).append(r["id"])
        for k in keys:
            data[r["group"]].setdefault(r["stage"], {}).setdefault(k, []).append(r["values"][k])
        ids.setdefault(r["group"], set()).add(r["id"])

    measures = cfg["measures"]
    comp_ind = {}

    descriptive = []
    for grp in data:
        for stage in measures:
            for k in keys:
                d = _describe(data[grp].get(stage, {}).get(k, []))
                descriptive.append({"group": grp, "stage": stage, "key": k,
                                    **d, "ru": inds[k]["ru"], "zh": inds[k]["zh"]})

    # 综合分（各指标均分的平均值）
    comp = {}
    for grp in data:
        for stage in measures:
            vals = [data[grp].get(stage, {}).get(k, []) for k in keys]
            n = min((len(v) for v in vals if v), default=0)
            if n == 0:
                comp[(grp, stage)] = []
                continue
            arr = np.array([[_safe(v[i]) for v in vals] for i in range(n)], float)
            comp[(grp, stage)] = np.nanmean(arr, axis=1)

    normality = []
    for grp in data:
        for stage in measures:
            for k in keys:
                x = np.array([v for v in data[grp].get(stage, {}).get(k, []) if v is not None], float)
                if len(x) >= 3:
                    p = float(st.shapiro(x).pvalue)
                    normality.append({"group": grp, "stage": stage, "key": k,
                                      "n": len(x), "p": round(p, 4),
                                      "normal": bool(p > ALPHA)})
    # 综合分正态
    for (grp, stage), x in comp.items():
        if len(x) >= 3:
            p = float(st.shapiro(x).pvalue)
            normality.append({"group": grp, "stage": stage, "key": "ИТОГО / 总分",
                              "n": len(x), "p": round(p, 4), "normal": bool(p > ALPHA)})

    comparisons = []

    def add(comparison, key, res, note=""):
        comparisons.append({"comparison": comparison, "key": key,
                            "ru": inds.get(key, {}).get("ru", key),
                            "zh": inds.get(key, {}).get("zh", key),
                            **res, "verdict": _verdict(res.get("p")), "note": note})

    labels = {
        "init": ("ЭГ vs КГ, замер «до»", "实验组 vs 对照组（前测）"),
        "fin": ("ЭГ vs КГ, замер «после»", "实验组 vs 对照组（后测）"),
        "eg": ("ЭГ: «до» → «после»", "实验组：前测→后测"),
        "cg": ("КГ: «до» → «после»", "对照组：前测→后测"),
        "gain": ("Прирост (Δ): ЭГ vs КГ", "增益（Δ）：实验组 vs 对照组"),
    }

    for k in keys + ["ИТОГО / 总分"]:
        def arr(grp, stage):
            if k == "ИТОГО / 总分":
                return comp.get((grp, stage), np.array([]))
            return np.array([v for v in data.get(grp, {}).get(stage, {}).get(k, [])
                             if v is not None], float)

        eg0, cg0 = arr("ЭГ", "до"), arr("КГ", "до")
        eg1, cg1 = arr("ЭГ", "после"), arr("КГ", "после")
        add("init", k, _independent(eg0, cg0, force_nonparam), "сопоставимость групп / 可比性")
        add("fin", k, _independent(eg1, cg1, force_nonparam), "итоговый срез / 后测")
        add("eg", k, _paired(eg0, eg1, force_nonparam))
        add("cg", k, _paired(cg0, cg1, force_nonparam))
        d_eg = eg1 - eg0 if len(eg0) == len(eg1) else np.array([])
        d_cg = cg1 - cg0 if len(cg0) == len(cg1) else np.array([])
        add("gain", k, _independent(d_eg, d_cg, force_nonparam), "сравнение прироста / 增益比较")

    # 文字结论
    summary = []
    for row in comparisons:
        if row["comparison"] == "init":
            continue
        p = row["p"]
        if p is None:
            continue
        if p < 0.001:
            ptxt = "p < 0,001"
        else:
            ptxt = f"p = {p:.3f}".replace(".", ",")
        eff = "" if row["effect"] is None or (isinstance(row["effect"], float) and math.isnan(row["effect"])) \
            else f", {row['effect_name']} = {str(row['effect']).replace('.', ',')}"
        summary.append(f"{row['ru']}: {row['test']}, {ptxt}{eff} — {row['verdict']}")

    out = {
        "alpha": ALPHA,
        "n": {g: len(v) for g, v in ids.items()},
        "descriptive": descriptive,
        "composite": {f"{g}|{s}": _describe(np.asarray(comp[(g, s)], float)) for (g, s) in comp},
        "normality": normality,
        "comparisons": comparisons,
        "summary_ru": summary,
        "labels": labels,
    }
    # уровни: критерий → показатель → уровень, доли и их сравнение (φ*, χ²)
    levels = levels_analysis(cfg, include_phi=include_phi)
    out["levels"] = levels
    out["summary_ru"] = summary + [f"Уровни. {c['summary_ru']}" for c in levels["criteria"]]
    return out


def _safe(v):
    return np.nan if v is None else float(v)


def save(stats: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)


def to_markdown(stats: dict, cfg: dict) -> str:
    """生成可读报告（俄文为主，中文括注）。"""
    L = []
    L.append("# Результаты статистической обработки / 统计结果\n")
    n = stats["n"]
    L.append(f"Объём выборки: ЭГ — {n.get('ЭГ', 0)}, КГ — {n.get('КГ', 0)}; "
             f"уровень значимости α = {stats['alpha']}.\n")
    L.append("## 1. Описательная статистика\n")
    L.append("| Группа | Замер | Показатель | n | M | SD | Me | Q1–Q3 |")
    L.append("|---|---|---|---|---|---|---|---|")
    for d in stats["descriptive"]:
        L.append(f"| {d['group']} | {d['stage']} | {d['ru']} ({d['zh']}) | {d['n']} | "
                 f"{d['M']} | {d['SD']} | {d['Me']} | {d['Q1']}–{d['Q3']} |")
    L.append("\n## 2. Сравнение групп и срезов\n")
    L.append("| Сравнение | Показатель | Тест | Стат. | p | Эффект | Вывод |")
    L.append("|---|---|---|---|---|---|---|")
    for c in stats["comparisons"]:
        eff = "—" if c["effect"] is None or (isinstance(c["effect"], float) and math.isnan(c["effect"])) \
            else f"{c['effect']} ({c['effect_name']})"
        L.append(f"| {c['comparison']} | {c['ru']} | {c['test']} | {c['stat']} | {c['p']} | {eff} | {c['verdict']} |")
    L.append("\n## 3. Уровни сформированности критериев / 水平分布\n")
    levels = stats.get("levels") or {}
    lvls = levels.get("levels") or []
    stages = cfg.get("measures") or ["до", "после"]
    s0, s1 = stages[0], stages[-1]
    L.append(f"Границы уровней: {levels.get('levels_text', '')}.\n")
    L.append("### 3.1 Распределение по уровням, чел. / %\n")
    head = ["Критерий", "Уровень", f"ЭГ {s0}", f"ЭГ {s1}", f"КГ {s0}", f"КГ {s1}"]
    L.append("| " + " | ".join(head) + " |")
    L.append("|" + "---|" * len(head))
    for c in levels.get("criteria", []):
        for lv in lvls:
            cells = [f"{c['ru']} ({c['zh']})", f"{lv['ru']} ({lv['zh']})"]
            for g, s in (("ЭГ", s0), ("ЭГ", s1), ("КГ", s0), ("КГ", s1)):
                d = c["dist"].get(f"{g}|{s}", {}).get(lv["key"], {"n": 0, "pct": 0.0})
                cells.append(f"{d['n']} / {_num(d['pct'])} %")
            L.append("| " + " | ".join(cells) + " |")
        sup = c.get("sup") or {}
        cells = ["", "СУП (1,0–3,0)"]
        for g, s in (("ЭГ", s0), ("ЭГ", s1), ("КГ", s0), ("КГ", s1)):
            cells.append(_num(sup.get(f"{g}|{s}"), 2))
        L.append("| " + " | ".join(cells) + " |")
    L.append("\nСУП = (a + 2b + 3c) / 100, где a, b, c — доли низкого, среднего и высокого "
             "уровней в процентах (шкала 1,0–3,0). G = СУП(после) − СУП(до).\n")

    has_phi = any((c["tests"].get(k) or {}).get("phi") is not None
                  for c in levels.get("criteria", []) for k in ("init", "fin"))
    L.append("\n### 3.2 Сравнение долей: χ² Пирсона" + (" и φ*-угловое преобразование Фишера" if has_phi else "") + "\n")
    head = ["Критерий", "Срез", "χ²", "df", "p (χ²)", "V Крамера", "Мин. ожид."]
    if has_phi:
        head += ["φ*", "p (φ*)"]
    L.append("| " + " | ".join(head) + " |")
    L.append("|" + "---|" * len(head))
    for c in levels.get("criteria", []):
        for name, key in (("до", "init"), ("после", "fin")):
            t = c["tests"].get(key) or {}
            phi, chi = t.get("phi") or {}, t.get("chi2") or {}
            cells = [c['ru'], name,
                     _num(chi.get("stat"), 2), str(chi.get("dof", "—")),
                     _pr(chi.get("p")), _num(chi.get("V"), 2),
                     _num(chi.get("expected_min"), 2)]
            if has_phi:
                cells += [_num(phi.get("stat"), 2), _pr(phi.get("p"))]
            L.append("| " + " | ".join(cells) + " |")
    L.append("\nχ² — критерий Пирсона по таблице сопряжённости «уровень × группа» на одном срезе; "
             "ν = (C − 1)(R − 1), где C — число заполненных уровней (ν = 1 или 2). "
             "Критические значения: 5,991 (α = 0,05), 9,210 (α = 0,01), "
             "13,816 (α = 0,001). Если минимальная ожидаемая частота < 5, результат χ² приводится "
             "как ориентировочный. Выбор χ² и СУП принят по практике школы Герцена "
             "(методичка не фиксирует критерий для долей).\n")

    L.append("\n### 3.3 СУП и прирост G\n")
    L.append("| Критерий | СУП ЭГ до | СУП ЭГ после | G (ЭГ) | СУП КГ до | СУП КГ после | G (КГ) |")
    L.append("|---|---|---|---|---|---|---|")
    for c in levels.get("criteria", []):
        sup, gain = c.get("sup") or {}, c.get("gain") or {}
        L.append(f"| {c['ru']} | {_num(sup.get(f'ЭГ|{s0}'), 2)} | {_num(sup.get(f'ЭГ|{s1}'), 2)} | "
                 f"{_num(gain.get('ЭГ'), 2)} | {_num(sup.get(f'КГ|{s0}'), 2)} | "
                 f"{_num(sup.get(f'КГ|{s1}'), 2)} | {_num(gain.get('КГ'), 2)} |")

    L.append("\nВнутригрупповой сдвиг доли высокого уровня (критерий Мак-Немара, «до → после»):\n")
    for c in levels.get("criteria", []):
        mc = c.get("tests", {}).get("mcnemar") or {}
        parts = []
        for g in ("ЭГ", "КГ"):
            m = mc.get(g) or {}
            parts.append(f"{g}: b = {m.get('b', '—')}, c = {m.get('c', '—')}, {_pr(m.get('p'))}")
        L.append(f"- {c['ru']}: " + "; ".join(parts) + ".")
    L.append("")
    L.append("\n## 4. Выводы\n")
    for s in stats["summary_ru"]:
        L.append(f"- {s}")
    return "\n".join(L)


def significance(c: dict) -> str:
    """Единая формулировка значимости по данным, а не по шаблону.

    Запрет «пустой значимости» (1322, с. 199): фраза «статистически значимо»
    печатается только при наличии statistic и p; иначе — описательная формулировка.
    """
    p = (c or {}).get("p")
    if p is None:
        return "динамика выражена (без статистической проверки)"
    if p < ALPHA:
        return "различия статистически значимы"
    return "различия статистически незначимы"


def validate(stats: dict) -> list[str]:
    """Автосверки перед публикацией: пустая значимость, согласованность p, суммы долей."""
    issues: list[str] = []
    for c in stats.get("comparisons", []):
        if c.get("stat") is not None and c.get("p") is None:
            issues.append(f"{c.get('comparison')} / {c.get('ru')}: есть статистика "
                          f"{c.get('stat')}, но p не рассчитан")
        if "значим" in str(c.get("verdict", "")) and c.get("p") is None:
            issues.append(f"{c.get('comparison')} / {c.get('ru')}: вывод о значимости без p")
    for c in stats.get("comparisons", []):
        if not str(c.get("test", "")).startswith("t-") or c.get("df") is None or c.get("p") is None:
            continue
        p2 = float(2 * st.t.sf(abs(float(c["stat"])), int(c["df"])))
        p1 = float(c["p"])
        if (p1 < 0.001) != (p2 < 0.001) or (p1 < ALPHA) != (p2 < ALPHA):
            issues.append(f"{c.get('comparison')} / {c.get('ru')}: {c.get('test')} = "
                          f"{c.get('stat')} при df = {c.get('df')} даёт p = {p2:.4g}, "
                          f"в отчёте p = {p1}")
    lv = stats.get("levels") or {}
    if lv.get("levels"):
        keys = [x["key"] for x in lv["levels"]]
        for cr in lv.get("criteria", []):
            for name, d in (cr.get("dist") or {}).items():
                s = sum(d.get(k, {}).get("pct", 0.0) for k in keys)
                if abs(s - 100.0) > 0.2:
                    issues.append(f"{cr['ru']} / {name}: сумма долей уровней {s:.1f} % ≠ 100")
            for tag in ("init", "fin"):
                chi = ((cr.get("tests") or {}).get(tag) or {}).get("chi2") or {}
                if chi.get("stat") is not None and chi.get("dof"):
                    p2 = float(st.chi2.sf(float(chi["stat"]), int(chi["dof"])))
                    if abs(p2 - float(chi.get("p") or 0)) > 0.01:
                        issues.append(f"{cr['ru']} / {tag}: χ² = {chi['stat']} при ν = "
                                      f"{chi['dof']} даёт p = {p2:.4g}, в отчёте p = {chi.get('p')}")
            fin = ((cr.get("tests") or {}).get("fin") or {}).get("chi2") or {}
            if fin.get("stat") is None and "статистически значим" in str(cr.get("summary_ru", "")):
                issues.append(f"{cr['ru']}: текст заявляет значимость без χ²")
    return issues
