# -*- coding: utf-8 -*-
"""项目骨架：config.json + data.xlsx 模板 + model.json（结构模型图的默认骨架）。"""
from __future__ import annotations
import json
import os
import random

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

BOLD = Font(name="Times New Roman", bold=True, size=11)
HEAD = PatternFill("solid", fgColor="E8E8E8")
THIN = Side(style="thin", color="999999")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")

# ---------------------------------------------------------------- 指标预设库
RUBRIC_5 = [
    "1 — не владеет, ошибки устойчивы / 完全不会，错误稳定",
    "2 — частично, требуется постоянная помощь / 部分掌握，需持续提示",
    "3 — в целом верно, ошибки единичны / 基本正确，个别错误",
    "4 — уверенно, незначительные погрешности / 熟练，仅有小瑕疵",
    "5 — свободно и осознанно, переносит в новую ситуацию / 自如且自觉，可迁移",
]

PROFILES = {
    "dukhovye": [
        ("intonacia", "Интонация", "音准", "точность высоты звука, строй в октавах и при переходах"),
        ("ritm", "Ритмическая точность", "节奏准确", "артикуляция длительностей, чувство пульса и синкоп"),
        ("zvuk", "Качество звука и дыхание", "音色与气息", "опора дыхания, ровность тембра, полётность"),
        ("tehnika", "Техника (аппликатура, пальцы)", "技巧（指法）", "беглость, координация пальцев, чистота смены позиций"),
        ("vyrazit", "Музыкальная выразительность", "音乐表现力", "фразировка, динамика, агогика, стиль"),
        ("motivacia", "Учебная мотивация", "学习动机", "интерес к занятиям, регулярность практики, инициатива"),
    ],
    "klavishnye": [
        ("zvuk", "Звукоизвлечение и туше", "触键与发声", "вес руки, глубина и ровность звука"),
        ("ritm", "Ритмическая точность", "节奏准确", "метро-ритмическая устойчивость, полиритмия"),
        ("koord", "Координация и аппликатура", "协调与指法", "согласованность рук, аппликатурная логика"),
        ("pedal", "Педализация", "踏板", "смена педали, гармоническая ясность"),
        ("vyrazit", "Музыкальная выразительность", "音乐表现力", "фразировка, динамика, стиль"),
        ("motivacia", "Учебная мотивация", "学习动机", "интерес, регулярность, самостоятельность"),
    ],
    "smyчkovye": [
        ("intonacia", "Интонация", "音准", "высота звука, слуховой контроль"),
        ("smyczok", "Ведение смычка", "运弓", "распределение, точка контакта, плавность"),
        ("ritm", "Ритмическая точность", "节奏准确", "пульс, штриховая артикуляция"),
        ("postanovka", "Постановка исполнительского аппарата", "演奏姿势", "корпус, руки, свобода аппарата"),
        ("vyrazit", "Музыкальная выразительность", "音乐表现力", "фразировка, звуковая культура"),
        ("motivacia", "Учебная мотивация", "学习动机", "интерес, регулярность, инициатива"),
    ],
    "vokal": [
        ("intonacia", "Интонация и слух", "音准与听觉", "чистота интонирования, слуховой самоконтроль"),
        ("dyhanie", "Певческое дыхание", "歌唱呼吸", "опора, фразировочное дыхание"),
        ("dikcia", "Дикция и артикуляция", "咬字吐字", "разборчивость, работа артикуляционного аппарата"),
        ("rezonans", "Резонанс и тембр", "共鸣与音色", "позиция звука, ровность регистров"),
        ("vyrazit", "Музыкальная выразительность", "音乐表现力", "интерпретация, динамика, сценичность"),
        ("motivacia", "Учебная мотивация", "学习动机", "интерес, регулярность, инициатива"),
    ],
    "obshcheped": [
        ("znania", "Теоретические знания", "理论知识", "освоение понятий, терминологии, фактов"),
        ("umenia", "Умения", "技能", "применение знаний в типовых заданиях"),
        ("navyki", "Навыки", "技巧", "автоматизация, перенос в новую ситуацию"),
        ("motivacia", "Мотивация", "动机", "интерес, настойчивость, цели учения"),
        ("samost", "Самостоятельность", "自主性", "планирование, самопроверка, работа с материалом"),
        ("refleksia", "Рефлексия", "反思", "самооценка, анализ ошибок, коррекция"),
    ],
}

PROFILE_TITLES = {
    "dukhovye": ("Духовые инструменты (флейта, кларнет, саксофон)", "吹管乐器（长笛、单簧管、萨克斯）"),
    "klavishnye": ("Фортепиано", "键盘（钢琴）"),
    "smychkovye": ("Струнно-смычковые инструменты", "弓弦乐器"),
    "vokal": ("Вокальное исполнительство", "声乐"),
    "obshcheped": ("Общая педагогика", "通用教育学"),
}


# ---------------------------------------------------------------- критерии и уровни
# Три критерия — по традиции герценовских диссертаций: мотивационный, когнитивный,
# операционально-деятельностный. К каждому критерию привязаны показатели; уровни
# задаются границами баллов. И привязка, и границы настраиваются в config.json.
LEVELS = [
    {"key": "low", "ru": "низкий", "alt_ru": "пороговый", "zh": "低", "min": 1.0, "max": 2.5},
    {"key": "medium", "ru": "средний", "alt_ru": "повышенный", "zh": "中", "min": 2.6, "max": 3.9},
    {"key": "high", "ru": "высокий", "alt_ru": "продвинутый", "zh": "高", "min": 4.0, "max": 5.0},
]

CRITERIA_TITLES = {
    "motivacionnyj": ("Мотивационный", "动机",
                      "отношение к музыкальным занятиям, устойчивость интереса, "
                      "самостоятельность и рефлексия учебных действий"),
    "kognitivnyj": ("Когнитивный", "认知",
                    "знания и музыкально-слуховые представления, понимание стиля, "
                    "жанра и средств музыкальной выразительности"),
    "operacionalnyj": ("Операционально-деятельностный", "操作活动",
                       "владение исполнительской техникой и умение применять её "
                       "при решении художественной задачи"),
}

# привязка показателей к критериям по профилям (настраивается в config.json)
CRITERIA_KEYS = {
    "dukhovye": {
        "motivacionnyj": ["motivacia"],
        "kognitivnyj": ["intonacia", "vyrazit"],
        "operacionalnyj": ["ritm", "zvuk", "tehnika"],
    },
    "klavishnye": {
        "motivacionnyj": ["motivacia"],
        "kognitivnyj": ["vyrazit"],
        "operacionalnyj": ["zvuk", "ritm", "koord", "pedal"],
    },
    "smychkovye": {
        "motivacionnyj": ["motivacia"],
        "kognitivnyj": ["intonacia", "vyrazit"],
        "operacionalnyj": ["smyczok", "ritm", "postanovka"],
    },
    "vokal": {
        "motivacionnyj": ["motivacia"],
        "kognitivnyj": ["intonacia", "vyrazit"],
        "operacionalnyj": ["dyhanie", "dikcia", "rezonans"],
    },
    "obshcheped": {
        "motivacionnyj": ["motivacia", "samost", "refleksia"],
        "kognitivnyj": ["znania", "umenia"],
        "operacionalnyj": ["navyki"],
    },
}


def level_span(level: dict) -> str:
    """Границы уровня по-русски: «1,0–2,5»."""
    return f"{level['min']:.1f}–{level['max']:.1f}".replace(".", ",")


def levels_text(levels: list | None = None) -> str:
    """Границы всех уровней одной строкой — для таблицы инструментария."""
    levels = levels or LEVELS
    parts = []
    for lv in levels:
        name = lv["ru"] + (f" ({lv['alt_ru']})" if lv.get("alt_ru") else "")
        parts.append(f"{name} — {level_span(lv)}")
    return "; ".join(parts)


def level_of(value, levels: list | None = None) -> dict | None:
    """Отнести балл к уровню по границам (верхняя граница уровня включительно)."""
    if value is None:
        return None
    levels = levels or LEVELS
    v = float(value)
    for lv in levels:
        if v <= float(lv["max"]) + 1e-9:
            return lv
    return levels[-1]


def _auto_assign(inds: list[dict]) -> dict[str, list[str]]:
    """Эвристика для custom-набора показателей: по смыслу ключа."""
    out = {k: [] for k in CRITERIA_TITLES}
    for ind in inds:
        k = str(ind["key"]).lower()
        if "motiv" in k:
            out["motivacionnyj"].append(ind["key"])
        elif "znan" in k or "umen" in k or "teor" in k:
            out["kognitivnyj"].append(ind["key"])
        else:
            out["operacionalnyj"].append(ind["key"])
    return out


def build_criteria(profile: str, inds: list[dict],
                   custom: dict | None = None) -> dict:
    """Собрать блок criteria: уровни + критерии с привязкой к показателям.

    Показатели, не попавшие ни в один критерий, уходят в операционально-
    деятельностный (и об этом пишется строка в листе «Критерии»).
    """
    keys = [i["key"] for i in inds]
    assign = custom or CRITERIA_KEYS.get(profile) or _auto_assign(inds)
    used: list[str] = []
    items = []
    for ckey, (cru, czh, cdesc) in CRITERIA_TITLES.items():
        inds_c = [k for k in assign.get(ckey, []) if k in keys and k not in used]
        if not inds_c:
            continue
        used += inds_c
        items.append({"key": ckey, "ru": cru, "zh": czh, "desc": cdesc,
                      "indicators": inds_c})
    left = [k for k in keys if k not in used]
    if left:
        if items:
            items[-1]["indicators"] += left
        else:
            items.append({"key": "integralnyj", "ru": "Интегральный", "zh": "综合",
                          "desc": "обобщённая оценка исполнительской подготовки",
                          "indicators": left})
    return {"levels": [dict(lv) for lv in LEVELS], "items": items}


def normalise_criteria(cfg: dict) -> dict:
    """Достать criteria из config.json; если их нет (старый проект) — собрать по профилю."""
    crit = cfg.get("criteria") or {}
    inds = cfg.get("indicators") or []
    keys = [i["key"] for i in inds]
    levels = crit.get("levels") or [dict(lv) for lv in LEVELS]
    items = []
    for it in crit.get("items") or []:
        inds_c = [k for k in (it.get("indicators") or []) if k in keys]
        if not inds_c:
            continue
        items.append({"key": it.get("key") or f"c{len(items) + 1}",
                      "ru": it.get("ru") or "Критерий",
                      "zh": it.get("zh") or "标准",
                      "desc": it.get("desc") or "",
                      "indicators": inds_c})
    if not items:
        return build_criteria(cfg.get("profile") or "dukhovye", inds)
    return {"levels": levels, "items": items}


def criteria_rows(cfg: dict) -> list[dict]:
    """Строки таблицы «Оценочно-технологический инструментарий» для Word."""
    crit = normalise_criteria(cfg)
    by_key = {i["key"]: i for i in cfg.get("indicators") or []}
    rows = []
    for it in crit["items"]:
        for n, k in enumerate(it["indicators"]):
            ind = by_key.get(k, {})
            rows.append({
                "criterion": f"{it['ru']} / {it['zh']}" if n == 0 else "",
                "crit_key": it["key"],
                "first_in_group": n == 0,
                "indicator": f"{ind.get('ru', k)} / {ind.get('zh', '')}".strip(" /"),
                "desc": ind.get("desc", ""),
                "levels": levels_text(crit["levels"]),
            })
    return rows


# ---------------------------------------------------------------- 默认结构模型
DEFAULT_MODEL = {
    "lang_note": "文本可按题目替换；стадии/критерии 与你的实验保持一致",
    "blocks": [
        {
            "id": "goal",
            "type": "goal",
            "title": "ЦЕЛЕВОЙ БЛОК",
            "sources": ["Социальный заказ", "ФГОС ВО", "Профессиональный стандарт «Педагог»"],
            "goal": "ЦЕЛЬ: формирование исполнительских умений обучающихся в системе дополнительного музыкального образования",
        },
        {
            "id": "concept",
            "type": "concept",
            "title": "КОНЦЕПТУАЛЬНЫЙ БЛОК",
            "left_title": "ТЕОРЕТИЧЕСКИЕ ОСНОВЫ И ИДЕИ",
            "left_lines": [
                "единство техники и художественного образа",
                "воспитание слуха и музыкального мышления",
                "постановка исполнительского аппарата как системы",
                "принцип «от простого к сложному» в практике",
            ],
            "right_title": "ПОДХОДЫ И ПРИНЦИПЫ",
            "right_lines": [
                "подходы: культурологический, личностно-ориентированный,",
                "компетентностный, деятельностный",
                "принципы: гуманизации, культуросообразности,",
                "систематичности, доступности, индивидуализации",
            ],
        },
        {
            "id": "algo",
            "type": "steps_loop",
            "title": "АЛГОРИТМИЧЕСКИЙ БЛОК",
            "steps": ["1. Диагностико-аналитический", "2. Проектировочный",
                      "3. Технологический", "4. Рефлексивно-оценочный"],
            "loop_label": "СОВЕРШЕНСТВОВАНИЕ",
        },
        {
            "id": "cond",
            "type": "items",
            "title": "БЛОК ОРГАНИЗАЦИОННО-ПЕДАГОГИЧЕСКИХ УСЛОВИЙ",
            "items": [
                "Обеспечение содержания обучения игре на музыкальном инструменте",
                "Разработка учебно-методического обеспечения и репертуара",
                "Разработка диагностического инструментария",
            ],
        },
        {
            "id": "tech",
            "type": "table",
            "title": "ТЕХНОЛОГИЧЕСКИЙ БЛОК",
            "rows": [
                ("Формы", "лекции; практические занятия; мастер-классы; индивидуальные уроки; самостоятельная работа"),
                ("Технологии", "развивающего обучения; проектное обучение; проблемное обучение; игровые; ИКТ"),
                ("Методы", "активные методы; показ и подражание; анализ исполнительских версий; работа с видеозаписью"),
                ("Средства", "учебные пособия; нотный материал; аудио- и видеозаписи; диагностические карты; метроном"),
            ],
        },
        {
            "id": "result",
            "type": "result",
            "title": "ОЦЕНОЧНО-РЕЗУЛЬТАТИВНЫЙ БЛОК",
            "diagnostic": "Диагностика уровня сформированности исполнительской подготовки по результатам теоретической, практической и самостоятельной работы",
            "criteria": "Критерии: мотивационный, когнитивный, операционально-деятельностный",
            "levels": "Уровни: низкий, средний, высокий",
            "result": "Результат: сформированность исполнительских умений обучающихся",
        },
    ],
}


def build_indicators(profile: str, custom: list[dict] | None = None) -> list[dict]:
    if custom:
        return custom
    if profile not in PROFILES:
        raise SystemExit(f"未知预设 {profile}；可选：{', '.join(PROFILES)}，或用 custom 自定义")
    return [
        {"key": k, "ru": ru, "zh": zh, "desc": d,
         "rubric": RUBRIC_5}
        for k, ru, zh, d in PROFILES[profile]
    ]


def init_project(outdir: str, profile: str = "dukhovye", lang: str = "both",
                 n_demo: int = 24, seed: int = 7, title: str = "",
                 custom: list[dict] | None = None, demo: bool = True) -> str:
    os.makedirs(outdir, exist_ok=True)
    inds = build_indicators(profile, custom)
    cfg = {
        "title": title or "Формирование исполнительских умений обучающихся в системе дополнительного музыкального образования",
        "profile": profile,
        "lang": lang,
        "style": "S1",
        "scale": {"min": 1, "max": 5},
        "stages": ["констатирующий", "формирующий", "контрольный"],
        "measures": ["до", "после"],
        "groups": {"ЭГ": "Экспериментальная группа", "КГ": "Контрольная группа"},
        "indicators": inds,
        # критерии (мотивационный / когнитивный / операционально-деятельностный),
        # привязка показателей и границы уровней — всё можно править вручную
        "criteria": build_criteria(profile, inds),
    }
    with open(os.path.join(outdir, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    with open(os.path.join(outdir, "model.json"), "w", encoding="utf-8") as f:
        json.dump(DEFAULT_MODEL, f, ensure_ascii=False, indent=2)

    wb = Workbook()
    ws = wb.active
    ws.title = "Инструкция"
    guide = [
        ["Виды / 使用说明", ""],
        ["Файл", "data.xlsx — единственный источник данных для статистики и графиков"],
        ["Лист «Участники»", "по одной строке на участника: ID, группа (ЭГ/КГ), возраст, стаж"],
        ["Лист «Данные»", "по одной строке на (участник × замер): ID, Группа, Этап (до/после), баллы 1–5"],
        ["Лист «Показатели»", "ключи и названия индикаторов; менять только вместе с config.json"],
        ["Лист «Критерии»", "критерий → показатели → границы уровней; правится в config.json "
                            "(блок criteria), лист — справочная копия"],
        ["Правило", "ЭГ и КГ должны быть сопоставимы по возрасту и стажу; один и тот же ID в обоих замерах"],
        ["Шкала", "1–5, целые числа; 3 = средний уровень, 5 = свободное владение"],
        ["注意", "只填数字；空白单元格会被统计脚本当作缺失值处理并报告"],
    ]
    for row in guide:
        ws.append(row)
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 95
    for c in ws["A"] + ws["B"]:
        c.alignment = WRAP

    wp = wb.create_sheet("Показатели")
    wp.append(["key", "Показатель / 指标", "中文", "Что оценивается / 评什么"])
    for i in inds:
        wp.append([i["key"], i["ru"], i["zh"], i["desc"]])
    wp.append([])
    wp.append(["Шкала / 评分标准", "", "", ""])
    for line in RUBRIC_5:
        wp.append(["", line, "", ""])
    for c in wp[1]:
        c.font, c.fill, c.border = BOLD, HEAD, BOX
    wp.column_dimensions["A"].width = 16
    wp.column_dimensions["B"].width = 42
    wp.column_dimensions["C"].width = 18
    wp.column_dimensions["D"].width = 60
    wp.freeze_panes = "A2"

    wcrit = wb.create_sheet("Критерии")
    wcrit.append(["Критерий", "Показатели", "Что оценивается", "Границы уровней"])
    by_key = {i["key"]: i for i in inds}
    for it in cfg["criteria"]["items"]:
        names = "; ".join(f"{by_key[k]['ru']} ({by_key[k]['zh']})"
                          for k in it["indicators"] if k in by_key)
        wcrit.append([f"{it['ru']} ({it['zh']})", names, it["desc"],
                      levels_text(cfg["criteria"]["levels"])])
    wcrit.append([])
    wcrit.append(["Уровень", "определяется по среднему баллу показателей критерия "
                             "(шкала 1–5); границы правятся в config.json → criteria.levels",
                  "", ""])
    for c in wcrit[1]:
        c.font, c.fill, c.border = BOLD, HEAD, BOX
    wcrit.column_dimensions["A"].width = 30
    wcrit.column_dimensions["B"].width = 46
    wcrit.column_dimensions["C"].width = 52
    wcrit.column_dimensions["D"].width = 58
    for row in wcrit.iter_rows():
        for c in row:
            c.alignment = WRAP
    wcrit.freeze_panes = "A2"

    wpart = wb.create_sheet("Участники")
    wpart.append(["ID", "Группа", "Возраст", "Стаж, лет", "Примечание"])
    wdata = wb.create_sheet("Данные")
    keys = [i["key"] for i in inds]
    wdata.append(["ID", "Группа", "Этап"] + keys + ["Средний балл"])

    if demo:
        rnd = random.Random(seed)
        rows_p, rows_d = [], []
        n_eg = n_demo // 2
        n_cg = n_demo - n_eg
        for gi, (grp, n) in enumerate((("ЭГ", n_eg), ("КГ", n_cg))):
            for i in range(1, n + 1):
                pid = f"{grp}-{i:02d}"
                age = rnd.choice([17, 18, 18, 19, 19, 20, 21])
                exp = rnd.choice([1, 1, 2, 2, 3, 4, 5])
                rows_p.append([pid, grp, age, exp, "демонстрационные данные / 演示数据"])
                base = {k: rnd.choice([2, 2, 3, 3]) for k in keys}
                for stage, gain_mu in (("до", 0.0), ("после", 1.55 if grp == "ЭГ" else 0.35)):
                    row = [pid, grp, stage]
                    vals = []
                    for k in keys:
                        v = base[k] + gain_mu + rnd.gauss(0, 0.45)
                        v = max(1, min(5, int(round(v))))
                        vals.append(v)
                    row += vals
                    row.append(round(sum(vals) / len(vals), 2))
                    rows_d.append(row)
        for r in rows_p:
            wpart.append(r)
        rows_d.sort(key=lambda r: (r[1], r[0], 0 if r[2] == "до" else 1))
        for r in rows_d:
            wdata.append(r)

    for sheet in (wpart, wdata):
        for c in sheet[1]:
            c.font, c.fill, c.border = BOLD, HEAD, BOX
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
    wpart.column_dimensions["A"].width = 10
    wpart.column_dimensions["B"].width = 10
    wpart.column_dimensions["C"].width = 9
    wpart.column_dimensions["D"].width = 11
    wpart.column_dimensions["E"].width = 34
    wdata.column_dimensions["A"].width = 10
    wdata.column_dimensions["B"].width = 10
    wdata.column_dimensions["C"].width = 10
    for col in range(4, 4 + len(keys)):
        wdata.column_dimensions[chr(64 + col)].width = 13
    wdata.column_dimensions[chr(64 + 4 + len(keys))].width = 14

    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5",
                        allow_blank=True, showErrorMessage=True,
                        errorTitle="Оценка 1–5", error="Введите целое число от 1 до 5")
    last_col = chr(64 + 3 + len(keys))
    dv.add(f"D2:{last_col}200")
    wdata.add_data_validation(dv)

    wb.save(os.path.join(outdir, "data.xlsx"))
    os.makedirs(os.path.join(outdir, "fig"), exist_ok=True)
    os.makedirs(os.path.join(outdir, "out"), exist_ok=True)
    return outdir


def load_project(projdir: str) -> dict:
    cfg = json.load(open(os.path.join(projdir, "config.json"), encoding="utf-8"))
    wb = load_workbook(os.path.join(projdir, "data.xlsx"), data_only=True)
    ws = wb["Данные"]
    head = [c.value for c in ws[1]]
    keys = [i["key"] for i in cfg["indicators"]]
    idx = {h: n for n, h in enumerate(head) if h}
    rows = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r or not r[0]:
            continue
        item = {"id": str(r[idx["ID"]]), "group": str(r[idx["Группа"]]),
                "stage": str(r[idx["Этап"]]),
                "values": {k: (None if r[idx[k]] is None else float(r[idx[k]])) for k in keys}}
        rows.append(item)
    no = ws.max_row - 1
    cfg["_rows"] = rows
    cfg["_n_rows"] = no
    cfg["_keys"] = keys
    cfg["criteria"] = normalise_criteria(cfg)
    return cfg
