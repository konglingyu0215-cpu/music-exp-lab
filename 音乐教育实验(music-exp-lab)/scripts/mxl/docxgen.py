# -*- coding: utf-8 -*-
"""生成 Word 章节：ГОСТ 版式（A4, 1,5 интервал, TNR 14, поля 25/10/20/20），
图注在下方 «Рисунок N — ...»，表注在上方 «Таблица N — ...»。"""
from __future__ import annotations
import math
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from . import project

RU_FONT = "Times New Roman"
CN_FONT = "SimSun"
_CJK = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f]")

# Стили подписей: в диссертациях школы Герцена единого стандарта нет (1322 — «Таблица N –»,
# 1139 — «Таблица N» / «Рис. N.», 1282 — «Схема N» / «Гистограмма N»), поэтому стиль вынесен
# в параметр --captions.
CAPTIONS = {
    "gost": {"tab": "Таблица {n} — ", "fig": "Рисунок {n} — ",
             "tab_gen": "таблицы {n}", "tab_nom": "таблица {n}", "fig_loc": "на рисунке {n}"},
    "school": {"tab": "Таблица {n} – ", "fig": "Рисунок {n} – ",
               "tab_gen": "таблицы {n}", "tab_nom": "таблица {n}", "fig_loc": "на рисунке {n}"},
    "short": {"tab": "Табл. {n}. ", "fig": "Рис. {n}. ",
              "tab_gen": "табл. {n}", "tab_nom": "табл. {n}", "fig_loc": "на рис. {n}"},
}


def _add_runs(p, text, size=14, bold=False, italic=False):
    """Разбить текст на кириллицу (TNR) и иероглифы (SimSun) — иначе SimSun
    растягивает кириллицу как полноширинные знаки."""
    for chunk in re.findall(r"[^\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f]+|"
                            r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f]+", text):
        if not chunk:
            continue
        is_cn = bool(_CJK.match(chunk))
        r = p.add_run(chunk)
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
        r.font.name = CN_FONT if is_cn else RU_FONT
        r._element.rPr.rFonts.set(qn("w:eastAsia"), CN_FONT)
    return p


def _share_shift(a: dict, b: dict) -> str:
    """Фраза о доле высокого уровня: рост/снижение/без изменений (нулевой сдвиг — словами)."""
    if abs(b["pct"] - a["pct"]) < 0.05:
        return f"не изменилась ({_fmt(a['pct'], 1)} % до и после)"
    verb = "выросла" if b["pct"] > a["pct"] else "снизилась"
    return (f"{verb} с {_fmt(a['pct'], 1)} до {_fmt(b['pct'], 1)} % "
            f"({a['n']} → {b['n']} чел.)")


def _pval(p) -> str:
    """p-значение по-русски: p = 0,032 или p < 0,001."""
    if p is None:
        return "p = —"
    return "p < 0,001" if float(p) < 0.001 else f"p = {_fmt(p, 3)}"


def _fmt(x, nd=2) -> str:
    if x is None:
        return "—"
    s = f"{float(x):.{nd}f}"
    return s.replace(".", ",")


def _p(doc, text="", size=14, bold=False, italic=False, align="justify",
       indent=1.25, spacing=1.5, space_after=0, cn=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = spacing
    pf.space_before = Pt(0)
    pf.space_after = Pt(space_after)
    pf.first_line_indent = Cm(indent) if indent else None
    p.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                   "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    _add_runs(p, text, size=size, bold=bold, italic=italic)
    return p


def _setup(doc):
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin, s.right_margin = Cm(2.5), Cm(1.0)
    s.top_margin, s.bottom_margin = Cm(2.0), Cm(2.0)
    st = doc.styles["Normal"]
    st.font.name = RU_FONT
    st.font.size = Pt(14)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), CN_FONT)
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.space_after = Pt(0)


def _heading(doc, text, level=1, cn=False):
    if level == 1:
        if doc.paragraphs or doc.tables:
            doc.add_page_break()
        _p(doc, text.upper(), size=14, bold=True, align="center", indent=0,
           space_after=6, cn=cn)
    else:
        p = _p(doc, text, size=14, bold=True, align="left", indent=1.25,
               space_after=6, cn=cn)
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.keep_with_next = True


def _fig(doc, path, caption, width_cm=16.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = None
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(path, width=Cm(width_cm))
    c = _p(doc, caption, size=12, align="center", indent=0, spacing=1.0, cn=True)
    c.paragraph_format.space_after = Pt(10)


def _table(doc, caption, header, rows, widths=None, fs=11, keep=None):
    cp = _p(doc, caption, size=12, align="left", indent=0, spacing=1.0,
            space_after=2, cn=True)
    cp.paragraph_format.keep_with_next = True      # подпись не отрывается от таблицы
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = trPr.makeelement(qn("w:tblHeader"), {})
    trPr.append(th)
    hdr = t.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        _add_runs(p, str(h), size=fs, bold=True)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.0
            _add_runs(p, str(v), size=fs)
    for side, w in (("left", 85), ("right", 85), ("top", 28), ("bottom", 28)):
        mar = t._tbl.tblPr.find(qn("w:tblCellMar"))
        if mar is None:
            mar = t._tbl.tblPr.makeelement(qn("w:tblCellMar"), {})
            t._tbl.tblPr.append(mar)
        el = mar.makeelement(qn(f"w:{side}"), {qn("w:w"): str(w), qn("w:type"): "dxa"})
        mar.append(el)
    if widths:
        t.autofit = False                       # фиксированная сетка: Word не пересжимает колонки
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    # строки не рвутся по странице; малая таблица (до 6 строк данных) переносится целиком
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr()
        trPr.append(trPr.makeelement(qn("w:cantSplit"), {}))
    if keep is None:
        keep = len(rows) <= 6
    if keep:
        for row in t.rows[:-1]:
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    return t


def _merge(t, col, r1, r2):
    """Объединить ячейки столбца col в строках r1..r2 (строка 0 — шапка)."""
    cell = t.cell(r1, col)
    if r2 > r1:
        cell = cell.merge(t.cell(r2, col))
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    return cell


def _fill_merged(cell, text, size=10.5, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER):
    """Текст в объединённую ячейку: убрать пустые абзацы, оставшиеся от merge()."""
    for extra in list(cell.paragraphs)[1:]:
        extra._element.getparent().remove(extra._element)
    p = cell.paragraphs[0]
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    p.alignment = align
    p.paragraph_format.line_spacing = 1.0
    _add_runs(p, str(text), size=size, bold=bold)


def _cell_pct(d: dict) -> str:
    return f"{d.get('n', 0)} ({_fmt(d.get('pct', 0.0), 1)} %)"


def _pcell(p) -> str:
    """p для ячейки таблицы: «< 0,001» вместо недопустимого «0,000»."""
    if p is None:
        return "—"
    return "< 0,001" if float(p) < 0.001 else _fmt(p, 3)


def _mean_of(stats: dict, group: str, stage: str, key: str):
    d = next((x for x in stats["descriptive"]
              if x["group"] == group and x["stage"] == stage and x["key"] == key), None)
    return (d or {}).get("M")


def level_rows(crits, levels, s0="до", s1="после"):
    """Строки таблицы «Распределение по уровням»: критерий × уровень × ЭГ/КГ (до/после).

    Под уровнями добавляется строка СУП = (a + 2b + 3c)/100 — среднеуровневый показатель,
    принятый в квалиметрии школы Герцена (1282, с. 161).
    """
    rows, spans = [], []
    for c in crits:
        start = len(rows) + 1
        for j, lv in enumerate(levels):
            name = f"{lv['ru']} ({lv['alt_ru']})" if lv.get("alt_ru") else lv["ru"]
            rows.append([
                c["ru"] if j == 0 else "",
                name,
                _cell_pct(c["dist"].get(f"ЭГ|{s0}", {}).get(lv["key"], {})),
                _cell_pct(c["dist"].get(f"ЭГ|{s1}", {}).get(lv["key"], {})),
                _cell_pct(c["dist"].get(f"КГ|{s0}", {}).get(lv["key"], {})),
                _cell_pct(c["dist"].get(f"КГ|{s1}", {}).get(lv["key"], {})),
            ])
        sup = c.get("sup") or {}
        rows.append(["", "СУП (1,0–3,0)"] + [
            _fmt(sup.get(f"{g}|{s}"), 2)
            for g, s in (("ЭГ", s0), ("ЭГ", s1), ("КГ", s0), ("КГ", s1))])
        spans.append((start, len(rows)))
    return rows, spans


def levels_prose(integ: dict, levels: list) -> str:
    """Абзац о долях высокого уровня (числа берутся из stats.json)."""
    hi = levels[-1]["key"]

    def d(g, s):
        return integ["dist"].get(f"{g}|{s}", {}).get(hi, {"n": 0, "pct": 0.0})

    eg0, eg1, cg0, cg1 = d("ЭГ", "до"), d("ЭГ", "после"), d("КГ", "до"), d("КГ", "после")
    t = integ["tests"]["fin"]
    phi, chi = t.get("phi") or {}, t.get("chi2") or {}
    txt = (f"Перевод индивидуальных баллов в уровни (низкий — 1,0–2,5; средний — 2,6–3,9; "
           f"высокий — 4,0–5,0) показал качественную сторону сдвига: в ЭГ доля "
           f"обучающихся с высоким уровнем интегрального балла {_share_shift(eg0, eg1)}, "
           f"в КГ — {_share_shift(cg0, cg1)}.")
    sup = integ.get("sup") or {}
    gain = integ.get("gain") or {}
    if sup.get("ЭГ|после") is not None:
        txt += (f" Среднеуровневый показатель (СУП = (a + 2b + 3c)/100) в ЭГ вырос с "
                f"{_fmt(sup.get('ЭГ|до'), 2)} до {_fmt(sup.get('ЭГ|после'), 2)}, в КГ — с "
                f"{_fmt(sup.get('КГ|до'), 2)} до {_fmt(sup.get('КГ|после'), 2)}; "
                f"прирост G в ЭГ составил {_fmt(gain.get('ЭГ'), 2)} против "
                f"{_fmt(gain.get('КГ'), 2)} в КГ.")
    if chi.get("stat") is not None and chi.get("p") is not None:
        if chi["p"] < 0.05:
            txt += (f" Различие долей по уровням между ЭГ и КГ на контрольном срезе "
                    f"статистически значимо: χ² = {_fmt(chi['stat'], 2)}, "
                    f"ν = {chi.get('dof', 2)}, {_pval(chi['p'])}, "
                    f"V = {_fmt(chi.get('V'), 2)}.")
        else:
            txt += (f" Различие долей по уровням между ЭГ и КГ на контрольном срезе "
                    f"статистически незначимо: χ² = {_fmt(chi['stat'], 2)}, "
                    f"{_pval(chi['p'])}.")
        if chi.get("valid") is False:
            txt += (" Минимальная ожидаемая частота в таблице сопряжённости ниже 5, "
                    "поэтому результат χ² следует читать как ориентировочный.")
    else:
        txt += " Статистическая проверка различия долей не проводилась."
    if phi.get("stat") is not None:
        txt += (f" Дополнительно, по φ*-угловому преобразованию Фишера: "
                f"φ* = {_fmt(phi['stat'], 2)}, {_pval(phi['p'])}.")
    return txt


def build(cfg: dict, stats: dict, figs: list[dict], out: str, lang: str = "both",
          model_files: dict | None = None, flow_files: dict | None = None,
          comp_files: dict | None = None, captions: str = "gost") -> str:
    doc = Document()
    _setup(doc)
    cap = CAPTIONS.get(captions or "gost", CAPTIONS["gost"])
    TN = {"instr": 1, "cmp": 2, "dyn": 3, "lvl": 4}
    inds = cfg["indicators"]
    n = stats["n"]
    n_eg, n_cg = n.get("ЭГ", 0), n.get("КГ", 0)
    cmp = {(c["comparison"], c["key"]): c for c in stats["comparisons"]}
    comp = stats.get("composite", {})
    fig_no = [0]
    # номера рисунков известны заранее — чтобы ссылки в тексте не расходились с подписями
    ind_figs = [f for f in (figs or [])
                if str(f.get("name", ""))[:2] in ("01", "02", "03", "04", "05", "06", "07")][:7]
    lvl_fig = next((f for f in (figs or []) if f.get("name") == "08_levels_criteria"), None)
    dyn_fig = next((f for f in (figs or []) if f.get("name") == "09_dynamics_criteria"), None)
    num, _nxt = {}, 1
    for _key, _on in (("flow", bool(flow_files)), ("cmp", bool(comp_files)),
                      ("model", bool(model_files))):
        if _on:
            num[_key] = _nxt
            _nxt += 1
    for _f in ind_figs:
        num[_f["name"]] = _nxt
        _nxt += 1
    if lvl_fig:
        num["08"] = _nxt
        _nxt += 1
    if dyn_fig:
        num["09"] = _nxt

    def figcap(title: str) -> str:
        fig_no[0] += 1
        return cap["fig"].format(n=fig_no[0]) + title

    def tcap(n: int, title: str) -> str:
        return cap["tab"].format(n=n) + title

    def fig_loc(n: int) -> str:
        return cap["fig_loc"].format(n=n)

    def tab_gen(n: int) -> str:
        return cap["tab_gen"].format(n=n)

    def tab_nom(n: int) -> str:
        return cap["tab_nom"].format(n=n)

    def sig_cmp(c: dict) -> str:
        """Формулировка значимости только при наличии p (запрет «пустой значимости»)."""
        p = (c or {}).get("p")
        if p is None:
            return "различия приведены без статистической проверки"
        return ("различия статистически значимы" if p < 0.05
                else "различия статистически незначимы")


    def stat_str(c: dict) -> str:
        """Имя критерия и статистика: без «голого» числа и без чужого имени теста."""
        c = c or {}
        t_ = c.get("test") or ""
        v = c.get("stat")
        if v is None:
            return ""
        val = _stat_num(v)
        if t_.startswith("U-Манна"):
            return f"U = {val}"
        if t_.startswith("t-"):
            df = c.get("df")
            return f"t = {val}" + (f"; df = {df}" if df is not None else "")
        if "Уилкоксон" in t_:
            return f"T = {val}"
        if "χ" in t_ or "Хи" in t_:
            return f"χ² = {val}"
        return (t_ + ": " if t_ else "") + val

    def cmp_str(c: dict) -> str:
        """«t = 1,589; df = 22; p = 0,126» — статистика вместе с именем критерия."""
        st_ = stat_str(c)
        p_ = _pval((c or {}).get("p"))
        return f"{st_}; {p_}" if st_ else p_

    def _stat_num(v) -> str:
        s = f"{abs(float(v)):.3f}".rstrip("0").rstrip(".")
        return s.replace(".", ",")

    def tab_in(n: int) -> str:
        """«в таблице 3» / «в табл. 3» — предложный падеж для связки в тексте."""
        return "в " + cap["tab_nom"].format(n=n).replace("таблица", "таблице")

    def effect_str(c: dict) -> str:
        """Мера эффекта с названием; голое число не печатаем."""
        c = c or {}
        v, name = c.get("effect"), c.get("effect_name") or ""
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return "эффект не рассчитан"
        t_ = c.get("test") or ""
        if name == "d":
            kind = "для связанных выборок" if "парн" in t_ else "для независимых выборок"
            return f"d = {_fmt(v, 2)} (Cohen, {kind})"
        if name == "r":
            src = "для U-Манна–Уитни" if t_.startswith("U") else "для T-Уилкоксона"
            return f"r = {_fmt(v, 2)} ({src})"
        return f"{name} = {_fmt(v, 2)}" if name else f"{_fmt(v, 2)}"

    def cval(g, s):
        return comp.get(f"{g}|{s}", {})

    # ---------------- 3.1
    _heading(doc, "3 Опытно-экспериментальная работа по формированию исполнительских умений "
                  "обучающихся")
    _heading(doc, "3.1 Организация и этапы опытно-экспериментальной работы", 2)
    _p(doc, f"В опытно-экспериментальной работе приняли участие {n_eg + n_cg} обучающихся: "
            f"экспериментальная группа (ЭГ) — {n_eg} человек, контрольная группа (КГ) — {n_cg} человек. "
            f"Группы были подобраны так, чтобы быть сопоставимыми по возрасту и стажу занятий.")
    _p(doc, "Эксперимент включал три этапа: констатирующий, формирующий и контрольный. "
            "На констатирующем этапе проводился входной замер по всем показателям, на формирующем — "
            "апробировалась предлагаемая методика, на контрольном — итоговый замер и статистическая "
            f"обработка результатов. Логика эксперимента представлена {fig_loc(1)}.")
    _p(doc, "Программа эксперимента включала входную диагностику по всем критериям, реализацию "
            "авторской методики на занятиях (формирующий этап) и итоговую диагностику с "
            "сопоставлением результатов ЭГ и КГ. Сравнение групп проводилось при соблюдении "
            "условий надёжности: единые критерии, показатели и границы уровней в обеих группах; "
            "общая пятибалльная шкала и один педагог-эксперт; равные сроки и объём занятий; "
            "статистическая проверка исходной сопоставимости групп.")
    if flow_files:
        _fig(doc, flow_files[0], figcap("Этапы опытно-экспериментальной работы"), width_cm=16.0)
    _p(doc, "Для оценки результата применялся оценочно-технологический инструментарий, построенный "
            f"по логике «критерий → показатель → уровень» ({tab_nom(1)}). Каждый показатель оценивался "
            "экспертом по пятибалльной шкале, где 1 — показатель не сформирован, 5 — сформирован на "
            "уровне свободного и осознанного владения; средний балл по показателям критерия "
            "соотносился с границами уровней, поэтому один и тот же инструментарий давал и "
            "количественный, и качественный результат.")
    crit_rows = project.criteria_rows(cfg)
    # уровни — по строке на уровень, границы не разрываются посередине
    lvl_cell = "\n".join(x.replace(" — ", ":\n")
                          for x in crit_rows[0]["levels"].split("; ")) if crit_rows else ""
    t1 = _table(doc, tcap(TN["instr"], "Оценочно-технологический инструментарий по оценке "
                                       "уровней сформированности показателей"),
                ["Критерий", "Показатель", "Что оценивается", "Уровни (границы)"],
                [[r["criterion"], r["indicator"], r["desc"],
                  lvl_cell if r["first_in_group"] else ""] for r in crit_rows],
                widths=[3.9, 4.3, 6.2, 3.1], fs=9.5)
    spans_c = {}
    for i, r in enumerate(crit_rows, 1):
        spans_c.setdefault(r["crit_key"], []).append(i)
    for rr in spans_c.values():
        if len(rr) > 1:
            _fill_merged(_merge(t1, 0, rr[0], rr[-1]),
                         crit_rows[rr[0] - 1]["criterion"], size=9.5)
    if len(crit_rows) > 1:
        _fill_merged(_merge(t1, 3, 1, len(crit_rows)), lvl_cell, size=9)
    _p(doc, "Статистическая обработка проводилась в два шага: сначала проверялась нормальность "
            "распределения (критерий Шапиро–Уилка) и однородность дисперсий (критерий Левина), затем "
            "выбирался соответствующий критерий — t-Стьюдента или U-Манна–Уитни для независимых "
            "выборок, t-парный или T-Уилкоксона для связанных. Уровень значимости принят α = 0,05.")

    # ---------------- 3.2
    _heading(doc, "3.2 Результаты констатирующего этапа", 2)
    init = cmp[("init", "ИТОГО / 总分")]
    e0, c0 = cval("ЭГ", "до"), cval("КГ", "до")
    _p(doc, f"На начало эксперимента средний интегральный балл в ЭГ составил "
            f"{_fmt(e0.get('M'))} ± {_fmt(e0.get('SD'))}, в КГ — {_fmt(c0.get('M'))} ± "
            f"{_fmt(c0.get('SD'))}. Сравнение групп по интегральному баллу: "
            f"{cmp_str(init)} — {sig_cmp(init)}, что позволяет "
            f"считать группы сопоставимыми.")
    _p(doc, f"Сопоставимость групп на констатирующем этапе проверялась по всем показателям "
            f"({tab_nom(TN['cmp'])}).")
    rows = []
    for ind in inds:
        a, b = by_key_values(stats, "init", ind["key"])
        rows.append([ind["ru"], _fmt(a[0]), _fmt(a[1]), _fmt(b[0]), _fmt(b[1]), _fmt(a[2], 3)])
    _table(doc, tcap(TN["cmp"], "Сопоставимость групп на констатирующем этапе (M ± SD)"),
           ["Показатель", "ЭГ, M", "ЭГ, SD", "КГ, M", "КГ, SD", "p"],
           rows, widths=[5.2, 2.3, 2.3, 2.3, 2.3, 2.6])
    diff0 = [ind["ru"] for ind in inds
             if (cmp.get(("init", ind["key"])) or {}).get("p") is not None
             and cmp[("init", ind["key"])]["p"] < 0.05]
    if diff0:
        _p(doc, "При этом по отдельным показателям (" + "; ".join(diff0) +
                ") исходные различия всё же достигли уровня значимости, что учитывалось при "
                "интерпретации прироста: сравнение проводилось и по динамике (Δ), а не только "
                "по итоговым баллам.")
    _p(doc, "Полученные данные показывают, что исходный уровень подготовки в обеих группах "
            "находится преимущественно на среднем уровне, а различия между группами носят "
            "случайный характер.")
    if comp_files:
        _p(doc, f"Логика сравнения групп и последовательность замеров показаны {fig_loc(num['cmp'])}.")
        _fig(doc, comp_files[0], figcap("Логика сравнения групп в эксперименте"), width_cm=16.0)

    # ---------------- 3.3
    _heading(doc, "3.3 Содержание формирующего этапа", 2)
    _p(doc, "[ВСТАВИТЬ: описание авторской методики — какие идеи и подходы положены "
            "в основу, как перестроены содержание, формы и методы занятий, как проводился "
            "формирующий этап и сколько он длился.]")
    if model_files:
        _p(doc, f"Модель формирования исполнительских умений обучающихся "
                f"представлена {fig_loc(num['model'])}.")
        _fig(doc, model_files[0], figcap("Модель формирования исполнительских умений "
                                         "обучающихся"), width_cm=16.0)
    _p(doc, "Модель включает целевой, концептуальный, алгоритмический блоки, блок "
            "организационно-педагогических условий, технологический и оценочно-результативный блоки. "
            "Переход между этапами обеспечивается за счёт обратной связи: результаты контрольного "
            "среза возвращаются в диагностико-аналитический этап и уточняют содержание обучения.")

    # ---------------- 3.4
    _heading(doc, "3.4 Результаты контрольного этапа", 2)
    fin = cmp[("fin", "ИТОГО / 总分")]
    p_eg, p_cg = cmp[("eg", "ИТОГО / 总分")], cmp[("cg", "ИТОГО / 总分")]
    e1, c1 = cval("ЭГ", "после"), cval("КГ", "после")
    _p(doc, f"После завершения формирующего этапа интегральный балл в ЭГ вырос с "
            f"{_fmt(e0.get('M'))} до {_fmt(e1.get('M'))} ({cmp_str(p_eg)}; {effect_str(p_eg)}), в КГ — с "
            f"{_fmt(c0.get('M'))} до {_fmt(c1.get('M'))} ({cmp_str(p_cg)}). "
            f"Итоговое сравнение групп: {cmp_str(fin)}, {effect_str(fin)} — "
            f"{sig_cmp(fin)} в пользу ЭГ.")
    _p(doc, f"Динамика показателей в ЭГ и итоговое сравнение групп приведены "
            f"{tab_in(TN['dyn'])}.")
    rows = []
    for ind in inds:
        f_ = cmp.get(("fin", ind["key"]))
        m_before = _mean_of(stats, "ЭГ", "до", ind["key"])
        m_after = _mean_of(stats, "ЭГ", "после", ind["key"])
        m_cg = _mean_of(stats, "КГ", "после", ind["key"])
        delta = (m_after - m_before) if (m_after is not None and m_before is not None) else None
        rows.append([ind["ru"], f"{_fmt(m_before)} → {_fmt(m_after)}", _fmt(delta, 2),
                     _fmt(m_after), _fmt(m_cg), _pcell(f_["p"]) if f_ else "—"])
    _table(doc, tcap(TN["dyn"], "Динамика показателей в ЭГ и итоговое сравнение групп"),
           ["Показатель", "ЭГ: до → после", "Δ, балл", "ЭГ, M", "КГ, M", "p"],
           rows, widths=[6.2, 3.4, 2.2, 1.9, 1.9, 1.9])
    if ind_figs:
        _p(doc, f"Динамика по каждому показателю представлена на рисунках "
                f"{num[ind_figs[0]['name']]}–{num[ind_figs[-1]['name']]}.")
    for f in ind_figs:
        _fig(doc, f["png"], figcap(f["caption_ru"]), width_cm=15.5)

    # ---------------- уровни: критерий → показатель → уровень
    lv = stats.get("levels") or {}
    crits = lv.get("criteria") or []
    lvls = lv.get("levels") or []
    integ = next((c for c in crits if c.get("key") == "ИТОГО / 总分"), None)
    hi_txt, hi_pcts = "", {}
    if crits and lvls:
        _p(doc, "Выбор χ² Пирсона для сравнения долей и среднеуровневого показателя (СУП) "
                "принят по практике диссертационных исследований школы Герцена: методика "
                "педагогического эксперимента задаёт требования к сопоставимости групп, проверке "
                "нормальности и оценке эффекта, но не фиксирует критерий для сравнения долей.")
        _p(doc, levels_prose(integ or crits[0], lvls))
        _p(doc, f"Распределение участников ЭГ и КГ по уровням сформированности критериев "
                f"представлено {tab_in(TN['lvl'])}.")
        rows, spans = level_rows(crits, lvls)
        t4 = _table(doc, tcap(TN["lvl"], "Распределение участников ЭГ и КГ по уровням "
                                         "сформированности критериев, чел. (%)"),
                    ["Критерий", "Уровень", "ЭГ до", "ЭГ после", "КГ до", "КГ после"],
                    rows, widths=[5.0, 2.5, 2.5, 2.5, 2.5, 2.5], fs=9)
        for r1, r2 in spans:
            if r2 > r1:
                _fill_merged(_merge(t4, 0, r1, r2), rows[r1 - 1][0], size=9)
        _p(doc, "Примечание. СУП = (a + 2b + 3c)/100, где a, b, c — доли низкого, среднего "
                "и высокого уровней, %.", size=10, indent=0, spacing=1.0, space_after=6)
        kg_high = (integ["dist"].get("КГ|после", {}).get(lvls[-1]["key"], {}).get("n", 0)
                   if integ else 0)
        tail = ("высокого уровня после эксперимента не достиг ни один обучающийся "
                "контрольной группы. Следовательно, прирост интегрального балла в ЭГ "
                "отражает не эффект усреднения, а качественное продвижение участников."
                if kg_high == 0 else
                f"высокого уровня после эксперимента достигли лишь {kg_high} обучающихся "
                "контрольной группы, тогда как в ЭГ продвижение носит массовый характер.")
        _p(doc, f"Данные {tab_gen(4)} показывают, что в ЭГ распределение смещается в сторону "
                "среднего и высокого уровней по всем трём критериям, тогда как в КГ продвижение "
                "ограничено переходом с низкого уровня на средний: " + tail)
        if integ:
            hi = lvls[-1]["key"]
            for g in ("ЭГ", "КГ"):
                for s in ("до", "после"):
                    hi_pcts[(g, s)] = integ["dist"].get(f"{g}|{s}", {}).get(
                        hi, {"n": 0, "pct": 0.0})
            hi_txt = ("Доля обучающихся с высоким уровнем интегрального балла "
                      f"в ЭГ {_share_shift(hi_pcts[('ЭГ', 'до')], hi_pcts[('ЭГ', 'после')])}, "
                      f"в КГ — {_share_shift(hi_pcts[('КГ', 'до')], hi_pcts[('КГ', 'после')])}.")
    if lvl_fig and "08" in num:
        _p(doc, f"Соотношение уровней по критериям в группах до и после эксперимента показано "
                f"{fig_loc(num['08'])}.")
        _fig(doc, lvl_fig["png"], figcap(lvl_fig["caption_ru"]), width_cm=16.2)
    if dyn_fig and "09" in num:
        _p(doc, f"Динамика средних значений по критериям от констатирующего к контрольному срезу "
                f"представлена {fig_loc(num['09'])}.")
        _fig(doc, dyn_fig["png"], figcap(dyn_fig["caption_ru"]), width_cm=15.5)

    # ---------------- выводы
    _heading(doc, "Выводы по третьей главе", 2)
    bullets = [
        f"Разработана и апробирована модель формирования исполнительских умений "
        f"обучающихся, включающая шесть взаимосвязанных блоков.",
        f"По итогам эксперимента средний интегральный балл в ЭГ вырос на "
        f"{_fmt((e1.get('M') or 0) - (e0.get('M') or 0))} балла и "
        f"{'статистически значимо превысил' if fin.get('p') is not None and fin['p'] < 0.05 else 'превысил'}"
        f" показатель КГ ({_pval(fin['p'])}).",
        f"Наибольший прирост в ЭГ зафиксирован по показателям: "
        f"{top_gain(stats, inds)}.",
        "Полученные результаты подтверждают гипотезу исследования и позволяют использовать "
        "предложенную методику в практике обучения музыкальному исполнительству.",
    ]
    if hi_txt:
        bullets.insert(3, hi_txt)
    for i, b in enumerate(bullets, 1):
        _p(doc, f"{i}. {b}")

    if lang != "ru":
        _heading(doc, "小结（中文）", 2)
        _p(doc, f"本章基于 n = {n_eg + n_cg} 名被试（实验组 {n_eg} 人、对照组 {n_cg} 人）的"
                f"前后测数据，说明三阶段实验流程、六块教学模型与统计结果。实验组综合分由 "
                f"{_fmt(e0.get('M'))} 提升到 {_fmt(e1.get('M'))}，组间后测差异"
                f"（{_pval(fin['p'])}）支持研究假设。", cn=True)
        if hi_txt:
            eg_a, eg_b = hi_pcts[("ЭГ", "до")]["pct"], hi_pcts[("ЭГ", "после")]["pct"]
            cg_a, cg_b = hi_pcts[("КГ", "до")]["pct"], hi_pcts[("КГ", "после")]["pct"]
            _p(doc, f"按等级看，实验组综合分处于高水平者由 {eg_a:.1f}% 升至 {eg_b:.1f}%，"
                    f"对照组为 {cg_a:.1f}% → {cg_b:.1f}%，说明实验组出现了向高水平的质量跃迁。",
               cn=True)

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    doc.save(out)
    for msg in audit_docx(out):
        print(f"[проверка] {msg}")
    return out


def by_key_values(stats: dict, comp: str, key: str):
    """从 descriptive 取 (M, SD, p) 三元组：返回 (ЭГ, КГ) 两组的 (M, SD, p)。"""
    c = next((x for x in stats["comparisons"] if x["comparison"] == comp and x["key"] == key), None)
    stage = "до" if comp == "init" else "после"
    out = []
    for g in ("ЭГ", "КГ"):
        d = next((x for x in stats["descriptive"]
                  if x["group"] == g and x["stage"] == stage and x["key"] == key), None)
        out.append(((d or {}).get("M"), (d or {}).get("SD"), (c or {}).get("p")))
    return out


def top_gain(stats: dict, inds) -> str:
    gains = []
    for c in stats["comparisons"]:
        if c["comparison"] != "eg":
            continue
        d0 = next((x for x in stats["descriptive"] if x["group"] == "ЭГ" and x["stage"] == "до" and x["key"] == c["key"]), None)
        d1 = next((x for x in stats["descriptive"] if x["group"] == "ЭГ" and x["stage"] == "после" and x["key"] == c["key"]), None)
        if d0 and d1 and d0["M"] is not None and d1["M"] is not None:
            gains.append((d1["M"] - d0["M"], c["ru"]))
    gains.sort(reverse=True)
    return ", ".join(f"{name} (+{_fmt(g)})" for g, name in gains[:3])


CAP_TAB = re.compile(r"^(?:Таблица|Табл\.)\s*(\d+)")
CAP_FIG = re.compile(r"^(?:Рисунок|Рис\.)\s*(\d+)")


def audit_docx(path: str) -> list[str]:
    """Проверка собранного DOCX на инварианты диссертаций школы Герцена.

    Ловит разрывы нумерации таблиц/рисунков, отсутствие разделов и «пустую
    значимость» — фразу «статистически значимо» без p или χ² в том же абзаце.
    """
    issues: list[str] = []
    d = Document(path)
    tabs, figs = [], []
    for p in d.paragraphs:
        t = p.text.strip()
        m = CAP_TAB.match(t)
        if m:
            tabs.append(int(m.group(1)))
        m = CAP_FIG.match(t)
        if m:
            figs.append(int(m.group(1)))
    for name, seq, real in (("таблиц", tabs, len(d.tables)),
                            ("рисунков", figs, len(d.inline_shapes))):
        if seq and seq != list(range(1, len(seq) + 1)):
            issues.append(f"нумерация {name} не непрерывна: {seq}")
        if len(seq) != len(set(seq)):
            issues.append(f"повторяются номера {name}: {seq}")
        if seq and len(seq) != real:
            issues.append(f"подписей {name} — {len(seq)}, а объектов — {real}")
    body = "\n".join(p.text for p in d.paragraphs
                      if not (CAP_TAB.match(p.text.strip()) or CAP_FIG.match(p.text.strip())))
    tab_refs = {int(x) for x in re.findall(r"таблиц\w*\s+(\d+)", body, re.I)}
    fig_refs: set[int] = set()
    for m in re.finditer(r"рисунк\w*\s+(\d+)(?:\s*[–—-]\s*(\d+))?", body, re.I):
        a = int(m.group(1))
        b = int(m.group(2) or a)
        fig_refs.update(range(a, b + 1))
    real_tab = set(range(1, len(d.tables) + 1))
    real_fig = set(range(1, len(d.inline_shapes) + 1))
    miss_tab, miss_fig = sorted(real_tab - tab_refs), sorted(real_fig - fig_refs)
    if miss_tab:
        issues.append(f"нет ссылок в тексте на таблицы: {miss_tab}")
    if miss_fig:
        issues.append(f"нет ссылок в тексте на рисунки: {miss_fig}")
    heads = [p.text.strip() for p in d.paragraphs]
    for sec in ("3.1 ", "3.2 ", "3.3 ", "3.4 ", "Выводы по третьей главе"):
        if not any(h.startswith(sec) for h in heads):
            issues.append(f"нет раздела «{sec.strip()}»")
    for p in d.paragraphs:
        t = p.text
        if "статистически значим" in t and "p <" not in t and "p =" not in t and "χ²" not in t:
            issues.append(f"«статистически значим» без p: {t[:90]}…")
    return issues
