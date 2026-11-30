# -*- coding: utf-8 -*-
"""Шаг 0. Конструктор замысла эксперимента: тема + черновик + анкета.

Скилл ничего не выдумывает. Найденное в черновике цитируется дословно со
ссылкой на файл и место (страница PDF / абзац DOCX); отсутствующее помечается
«не найдено» и уходит в список вопросов автору. Ответы анкеты не перезаписывают
черновик молча: расхождения попадают в plan/conflicts.md.
"""
from __future__ import annotations

import datetime as _dt
import json
import time
import os
import re

from . import project, schemes, theme

VERSION = "1.0"

# --------------------------------------------------------------- анкета (12)
QUESTIONS = [
    {"id": "q1", "ru": "Тема диссертации — так, как она стоит на титуле",
     "zh": "论文题目（与封面一致）", "type": "text", "options": None,
     "why": "Тема задаёт рамку: от неё зависят объект, гипотеза и содержание главы 3."},
    {"id": "q2", "ru": "Путь к черновику (docx/pdf; можно несколько через запятую)",
     "zh": "草稿文件路径（docx/pdf，可多个，用逗号分隔）", "type": "text", "options": None,
     "why": "Из введения берутся цель, объект, предмет, гипотеза; из главы 1 — блоки модели."},
    {"id": "q3", "ru": "Своя формулировка идеи/гипотезы, если в черновике её нет",
     "zh": "如果草稿里没有，请写出你自己的研究设想／假设", "type": "long", "options": None,
     "why": "Гипотеза — ядро эксперимента; скилл не придумывает её за автора."},
    {"id": "q4", "ru": "Объект: кто обучается (возраст, ступень, учреждение)",
     "zh": "研究对象：学习者（年龄、学段、学校）", "type": "text", "options": None,
     "why": "От объекта зависят выборка, сроки и этические ограничения."},
    {"id": "q5", "ru": "Можно ли разделить участников на ЭГ и КГ",
     "zh": "能否把被试分为实验组和对照组", "type": "choice",
     "options": ["да", "нет", "не уверен(а)"],
     "why": "Без КГ сравнение долей и сдвига теряет доказательную силу."},
    {"id": "q6", "ru": "Сколько участников реально доступно (всего)",
     "zh": "实际可参与的被试总数", "type": "int", "options": None,
     "why": "n определяет выбор критерия, мощность и достижимость уровней."},
    {"id": "q7", "ru": "Сроки формирующего этапа: недель, часов в неделю",
     "zh": "形成阶段时间：周数、每周课时", "type": "text", "options": None,
     "why": "Равные сроки и объём занятий в ЭГ и КГ — условие сопоставимости."},
    {"id": "q8", "ru": "Кто оценивает и сколько экспертов (один и тот же до/после?)",
     "zh": "由谁评分、几位专家（前后测是否同一人）", "type": "text", "options": None,
     "why": "Один эксперт до и после снимает сдвиг за счёт смены оценщика."},
    {"id": "q9", "ru": "Какие методики/анкеты доступны (названия, авторы)",
     "zh": "可用的测量工具／问卷（名称、作者）", "type": "long", "options": None,
     "why": "Методики задают показатели и шкалу; без них критерии остаются декларацией."},
    {"id": "q10", "ru": "Инструмент и вид деятельности (флейта, фортепиано, вокал…)",
     "zh": "乐器／活动类型（笛子、钢琴、声乐等）", "type": "text", "options": None,
     "why": "Определяет профиль показателей в config.json и содержание занятий."},
    {"id": "q11", "ru": "Что уже описано в главе 1 как теоретическая модель",
     "zh": "第一章中已写成的理论模型内容", "type": "long", "options": None,
     "why": "Готовые блоки главы 1 переносятся в модель без переписывания."},
    {"id": "q12", "ru": "Ограничения: этика, доступ, время, оборудование",
     "zh": "限制条件：伦理、场地、时间、设备", "type": "long", "options": None,
     "why": "Ограничения проверяются чек-листом, а не обнаруживаются в конце."},
]

FIELD_TITLES = {
    "actual": "Актуальность",
    "object": "Объект исследования",
    "subject": "Предмет исследования",
    "goal": "Цель исследования",
    "hypothesis": "Гипотеза",
    "tasks": "Задачи исследования",
    "methods": "Методы исследования",
    "novelty": "Научная новизна",
    "theory": "Теоретическая значимость",
    "practice": "Практическая значимость",
    "base": "База исследования",
}

# Падежи и «плавающие» формулировки: «Объектом исследования является…»,
# «Объект исследования — …», «Задачи:», «Цель исследования заключается в…».
ANCHORS = [
    ("actual", r"Актуальность(?:\s+(?:исследования|темы|проблемы))?"),
    ("object", r"Объект(?:ом|а)?\s+исследования"),
    ("subject", r"Предмет(?:ом|а)?\s+исследования"),
    ("goal", r"Цель(?:ю|и)?\s+исследования"),
    ("hypothesis", r"Гипотеза(?:\s+исследования)?"),
    ("tasks", r"Задачи(?:\s+исследования)?"),
    ("methods", r"Методы(?:\s+исследования)?"),
    ("novelty", r"Научная\s+новизна"),
    ("theory", r"Теоретическая\s+значимость"),
    ("practice", r"Практическая\s+значимость"),
    ("base", r"Эмпирическ\w+\s+баз\w+\s+исследования|Баз(?:а|ой|у|е)\s+исследования"),
]
_ANCHOR_RE = re.compile("|".join("(?:%s)" % p for _, p in ANCHORS), re.I)
_STOP = set(
    "и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по "
    "только ее мне было вот от меня еще нет о из ему теперь когда даже ну вдруг ли если "
    "уже или ни быть был него до вас нибудь опять уж вам ведь там потом себя ничего ей "
    "может они тут где есть надо ней для мы тебя их чем была сам чтоб без будто чего раз "
    "тоже себе под будет ж тогда кто этот того потому этого какой совсем ним здесь этом "
    "один почти мой тем чтобы нее сейчас были куда зачем всех никогда можно при наконец "
    "два об другой хоть после над больше тот через эти нас про всего них какая много "
    "разве три эту моя впрочем хорошо свою этой перед иногда лучше чуть том нельзя такой "
    "им более всегда конечно всю между".split()
)


# --------------------------------------------------------------- вопросы
def questions_md() -> str:
    out = ["# Анкета замысла: 12 вопросов / 12 个问题", "",
           "Ответьте письменно (answers.json) или интерактивно (`--interactive`).",
           "Формат answers.json: `{\"q1\": \"…\", \"q5\": \"да\", \"q6\": 24, …}`.", "",
           "| id | Вопрос (RU) | 问题（中文） | Тип | Зачем спрашиваем |",
           "|----|-------------|-------------|-----|------------------|"]
    for q in QUESTIONS:
        opts = "; ".join(q["options"]) if q["options"] else q["type"]
        out.append(f"| {q['id']} | {q['ru']} | {q['zh']} | {opts} | {q['why']} |")
    out += ["", "## Как отвечать", "",
            "- Пишите факты, а не намерения: «доступны 24 ученика 5–6 классов» лучше, чем «много».",
            "- Если ответа нет — оставьте пусто: скилл пометит поле «не заполнено (оставлено автору)».",
            "- Ответы не перезаписывают черновик: расхождения попадут в `conflicts.md`.", ""]
    return "\n".join(out)


def load_answers(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        data = {str(k): v for k, v in enumerate(data)}
    known = {q["id"] for q in QUESTIONS}
    unknown = sorted(set(data) - known)
    if unknown:
        print(f"[план] неизвестные ключи ответов: {unknown} (игнорируются)")
    return {k: v for k, v in data.items() if k in known}


def ask_interactive(answers: dict) -> dict:
    print("Анкета замысла: Enter — пропустить вопрос.")
    for q in QUESTIONS:
        cur = answers.get(q["id"])
        hint = f" [{cur}]" if cur else ""
        val = input(f"{q['id']}. {q['ru']}{hint}: ").strip()
        if val:
            answers[q["id"]] = val
    return answers


# --------------------------------------------------------------- чтение черновика
def _clean(s: str) -> str:
    s = s.replace("\u00ad", "").replace("\u200b", "")
    s = re.sub(r"-\s*\n\s*", "", s)          # перенос слова через дефис
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    return s.strip()


def _docx_units(path: str):
    from docx import Document
    doc = Document(path)
    units = []
    for i, p in enumerate(doc.paragraphs):
        t = _clean(p.text)
        if t:
            units.append((t, f"абзац {i + 1}"))
    return units


def _pdf_units(path: str):
    import fitz
    doc = fitz.open(path)
    units = []
    for i, page in enumerate(doc):
        lines = [_clean(x) for x in page.get_text("text").splitlines()]
        if lines and lines[0].isdigit():
            lines = lines[1:]
        t = "\n".join(x for x in lines if x)
        if t:
            units.append((t, f"с. {i + 1}"))
    return units


def read_units(path: str):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".docx":
        return _docx_units(path)
    if ext == ".pdf":
        return _pdf_units(path)
    raise ValueError(f"поддерживаются .docx и .pdf, а не {ext}: {path}")


def _is_intro(t: str) -> bool:
    return bool(re.match(r"^\s*(?:\d{1,3}\s+)?ВВЕДЕНИЕ\b", t, re.I))


def _is_ch1(t: str) -> bool:
    return bool(re.search(r"(?m)^\s*ГЛАВА\s*(?:1\b|ПЕРВАЯ)", t, re.I))


def _is_ch2(t: str) -> bool:
    return bool(re.search(r"(?m)^\s*ГЛАВА\s*(?:2\b|ВТОРАЯ)|^\s*Выводы по главе 1", t, re.I))


def intro_range(units):
    start = next((i for i, (t, _) in enumerate(units) if _is_intro(t)), None)
    if start is None:
        start = 0
    end = next((i for i in range(start + 1, len(units)) if _is_ch1(units[i][0])), len(units))
    return start, end


def _next_anchor(txt: str, pos: int = 0):
    m = _ANCHOR_RE.search(txt, pos)
    return m.start() if m else None


def _trim(val: str, maxlen: int = 700) -> str:
    val = re.sub(r"^[\s:—–\-–]+", "", val)
    val = re.sub(r"\s+", " ", val).strip()
    if len(val) <= maxlen:
        return val
    cut = val[:maxlen]
    dot = cut.rfind(". ")
    if dot > maxlen * 0.5:
        return cut[:dot + 1].strip()
    return cut.rsplit(" ", 1)[0].strip() + " …"


def _value_at(units, ui: int, m, end_i: int, maxlen: int = 700) -> str:
    txt, _loc = units[ui]
    nxt = _next_anchor(txt, m.end())
    rest = txt[m.start():nxt] if nxt is not None else txt[m.start():]
    val = _trim(rest, maxlen)
    if len(val) < 90 and ui + 1 < end_i and not _ANCHOR_RE.search(units[ui + 1][0][:40]):
        val = _trim(val + " " + units[ui + 1][0], maxlen)
    return val


def _find_anchor(units, start: int, end: int, pattern: str):
    """Ищет якорь; предпочитает начало абзаца/строки, а не упоминание в тексте."""
    fallback = None
    rx = re.compile(pattern)
    for i in range(start, end):
        txt = units[i][0]
        for m in rx.finditer(txt):
            before = txt[max(0, m.start() - 12):m.start()]
            at_start = (m.start() <= 2) or before.endswith("\n") or before.endswith("\n ")
            hit = (i, m, at_start)
            if at_start:
                return hit
            if fallback is None:
                fallback = hit
    return fallback


def extract_intro(units, fname: str) -> dict:
    start, end = intro_range(units)
    fields = {}
    for key, pattern in ANCHORS:
        hit = _find_anchor(units, start, end, pattern)
        if not hit:
            fields[key] = {"key": key, "title": FIELD_TITLES[key], "found": False,
                           "value": "", "file": os.path.basename(fname), "loc": "",
                           "note": "не найдено в разделе «Введение»"}
            continue
        ui, m, at_start = hit
        val = _value_at(units, ui, m, end)
        note = ""
        if re.match(r"Объектом", m.group(0)):
            note = ("формулировка в творительном падеже («Объектом исследования является…») — "
                    "сверить с автором")
        found = len(val) >= 15
        fields[key] = {
            "key": key, "title": FIELD_TITLES[key], "found": found, "value": val if found else "",
            "file": os.path.basename(fname), "loc": units[ui][1],
            "note": note if found else "якорь найден, но поле пустое — проверить вручную",
        }
    return {"file": os.path.basename(fname), "units": len(units),
            "intro_locations": [units[start][1], units[end - 1][1]] if units else [],
            "fields": fields}


def extract_chapter1(units, after: int = 0) -> dict:
    start = next((i for i in range(after, len(units)) if _is_ch1(units[i][0])), None)
    if start is None:
        return {"found": False, "titles": [], "terms": [], "loc": ""}
    end = next((i for i in range(start + 1, len(units)) if _is_ch2(units[i][0])), len(units))
    pairs = []
    for txt, loc in units[start:end]:
        for ln in txt.split("\n"):
            pairs.append((ln, loc))
    titles, seen = [], set()
    i = 0
    while i < len(pairs):
        ln, loc = pairs[i]
        m = re.match(r"^\s*(1\.\d)\.?\s*(.*)$", ln)
        if not (m and m.group(2).strip()):
            i += 1
            continue
        num, parts, j = m.group(1), [m.group(2).strip()], i + 1
        while j < len(pairs) and len(parts) < 3:
            nxt = pairs[j][0].strip()
            if (not nxt or re.match(r"^1\.\d", nxt) or not nxt[0].isupper()
                    or nxt.endswith((".", ";")) or len(nxt) > 90):
                break
            parts.append(nxt)
            j += 1
        title = re.sub(r"\s+", " ", " ".join(parts)).strip(" .")
        if num not in seen and len(title) > 5:
            seen.add(num)
            titles.append({"num": num, "title": title[:160], "loc": loc})
        i = j if j > i else i + 1
    text = "\n".join(t for t, _ in units[start:end])
    return {"found": True, "titles": titles, "terms": _term_candidates(text),
            "loc": f"{units[start][1]}–{units[end - 1][1]}"}


def _term_candidates(text: str, limit: int = 10) -> list:
    quoted = re.findall(r"«([^»]{3,60})»", text)
    words = re.findall(r"[А-Яа-яЁё][А-Яа-яЁё-]{3,}", text.lower())
    words = [w.strip("-") for w in words]
    counts = {}
    for n in (2, 3):
        for i in range(len(words) - n + 1):
            gram = words[i:i + n]
            if gram[0] in _STOP or any(len(w) < 4 for w in gram):
                continue
            phrase = " ".join(gram)
            counts[phrase] = counts.get(phrase, 0) + 1
    top = sorted(((p, c) for p, c in counts.items() if c >= 2), key=lambda x: (-x[1], x[0]))[:limit]
    out, seen = [], set()
    for q in quoted:
        q = re.sub(r"\s+", " ", q).strip()
        if q and q.lower() not in seen:
            seen.add(q.lower())
            out.append({"term": q, "count": text.lower().count(q.lower()), "source": "цитата"})
    for p, c in top:
        if p not in seen and len(out) < limit + 6:
            seen.add(p)
            out.append({"term": p, "count": c, "source": "частотное словосочетание"})
    return out


def parse_draft(path: str) -> dict:
    units = read_units(path)
    intro = extract_intro(units, path)
    _s, intro_end = intro_range(units)
    ch1 = extract_chapter1(units, after=intro_end)
    return {"file": os.path.basename(path), "path": path, "intro": intro, "chapter1": ch1}


def parse_drafts(paths) -> dict:
    out = {"files": [], "intro": {k: None for k in FIELD_TITLES}, "chapter1": None,
           "skipped": []}
    for p in paths:
        if not p:
            continue
        if not os.path.exists(p):
            out["skipped"].append({"path": p, "reason": "файл не найден"})
            continue
        try:
            res = parse_draft(p)
        except Exception as e:  # noqa: BLE001 — честно сообщаем, не глотаем
            out["skipped"].append({"path": p, "reason": f"{type(e).__name__}: {e}"})
            continue
        out["files"].append(res["file"])
        for key, rec in res["intro"]["fields"].items():
            cur = out["intro"].get(key)
            if cur is None:
                out["intro"][key] = rec
            elif not cur["found"] and rec["found"]:
                rec["note"] = (rec.get("note") or "") + f"; также найдено в {res['file']}"
                out["intro"][key] = rec
        if out["chapter1"] is None and res["chapter1"]["found"]:
            out["chapter1"] = res["chapter1"]
    return out


# --------------------------------------------------------------- замысел
FIELD_ORDER = ["actual", "object", "subject", "goal", "hypothesis", "tasks",
               "methods", "novelty", "theory", "practice", "base"]
ANSWER_MAP = {"hypothesis": "q3", "methods": "q9"}
SAMPLE_WORDS = ("обучающ", "студент", "школьник", "учащ", "детей", "дети", "детск")
PROCESS_WORDS = ("процесс", "деятельн", "систем", "формирован", "обучен")
CRITICAL = ["topic", "object", "goal", "hypothesis"]
EMPTY = "___ (не заполнено: оставлено автору)"


def _norm(s: str) -> str:
    s = re.sub(r"[^0-9a-zа-яё]+", " ", (s or "").lower())
    return re.sub(r"\s+", " ", s).strip()


def _as_int(v, default=0):
    m = re.search(r"\d+", str(v or ""))
    return int(m.group(0)) if m else default


def _terms(s: str) -> set:
    stop = {"является", "которые", "которая", "также", "исследования"}
    return {w[:6] for w in _norm(s).split() if len(w) >= 4 and w not in stop}


def _relation(draft: str, ans: str) -> str:
    """«уточнение» — ответ пересказывает/сокращает цитату; иначе «расхождение»."""
    d, a = _terms(draft), _terms(ans)
    if not a or not d:
        return "расхождение"
    shared = d & a
    if len(shared) >= 2:
        return "уточнение"
    if shared and len(ans) <= 0.8 * len(draft):
        return "уточнение"
    return "расхождение"


def _resolve(draft_fields: dict, answers: dict) -> tuple[dict, list]:
    """Черновик главнее ответа анкеты.

    Ответ заполняет поле только там, где в черновике «не найдено». Если есть
    оба варианта: в макет идёт цитата черновика, ответ показывается как
    «уточнение» (не меняет суть) или «расхождение» (вопрос автору,
    в design.md не подставляется).
    """
    fields, conflicts = {}, []
    for key in FIELD_ORDER:
        rec = draft_fields.get(key) or {}
        ans = str(answers.get(ANSWER_MAP.get(key, ""), "") or "").strip()
        draft = str(rec.get("value") or "").strip() if rec.get("found") else ""
        pat = DISPLAY_STRIP.get(key)
        if draft and pat:
            draft = re.sub(r"^(?:" + pat + ")", "", draft, flags=re.I).strip() or draft
        note = rec.get("note", "")
        if draft:
            val, source = draft, "черновик"
            if ans:
                kind = _relation(draft, ans)
                tail = "уточнение, принят черновик" if kind == "уточнение" else "расхождение, см. conflicts.md"
                note = (note + " " if note else "") + f"ответ анкеты: {ans} ({tail})"
                conflicts.append({"field": key, "title": FIELD_TITLES[key], "type": kind,
                                  "answer": ans, "draft": draft, "loc": rec.get("loc", ""),
                                  "file": rec.get("file", ""),
                                  "question": ("Проверить, что ответ анкеты не сужает цитату черновика."
                                               if kind == "уточнение" else
                                               "Какой вариант считать рабочим: формулировку черновика или ответ анкеты?")})
        elif ans:
            val, source = ans, "анкета"
        else:
            val, source = "", "не заполнено"
        fields[key] = {"key": key, "title": FIELD_TITLES[key], "value": val,
                       "source": source, "loc": rec.get("loc", ""), "note": note,
                       "answer_note": ans if draft and ans else ""}
    return fields, conflicts


def build_plan(topic: str, answers: dict, draft_paths) -> dict:
    answers = dict(answers or {})
    topic = (topic or str(answers.get("q1", "") or "")).strip()
    drafts = parse_drafts(draft_paths or [])
    fields, conflicts = _resolve(drafts["intro"], answers)
    n = _as_int(answers.get("q6"), 0)
    plan = {
        "version": VERSION, "created": _dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "topic": topic, "answers": {q["id"]: answers.get(q["id"], "") for q in QUESTIONS},
        "draft": drafts, "fields": fields, "conflicts": conflicts,
        "sample": {"n": n, "eg": (n + 1) // 2, "kg": n // 2,
                   "population": str(answers.get("q4", "") or "").strip(),
                   "terms": str(answers.get("q7", "") or "").strip(),
                   "experts": str(answers.get("q8", "") or "").strip(),
                   "constraints": str(answers.get("q12", "") or "").strip()},
        "instrument": str(answers.get("q10", "") or "").strip(),
        "model_idea": str(answers.get("q11", "") or "").strip(),
    }
    a, b = str(answers.get("q7", "") or ""), plan["sample"]["terms"]
    plan["sample"]["weeks"] = _as_int(a, 0)
    plan["sample"]["hours"] = ""
    pop = plan["sample"].get("population") or ""
    plan["sample"]["text"] = ((pop + ", ") if pop else "") + f"n = {n} (ЭГ {plan['sample']['eg']} / КГ {plan['sample']['kg']})"
    mh = re.search(r"(\d+)\s*(?:час\w*|ч/нед\w*)", b, re.I)
    if mh:
        plan["sample"]["hours"] = mh.group(1)
    plan["check"] = check_plan(plan)
    return plan


def check_plan(plan: dict) -> dict:
    issues = []
    fld = plan.get("fields", {})
    if not (plan.get("topic") or "").strip():
        issues.append({"id": "topic", "critical": True, "problem": "не указана тема"})
    for key in ("object", "goal", "hypothesis"):
        if not (fld.get(key, {}).get("value") or "").strip():
            issues.append({"id": key, "critical": True,
                           "problem": f"поле «{FIELD_TITLES[key]}» пустое (нет ни в черновике, ни в анкете)"})
    n = plan.get("sample", {}).get("n", 0)
    if not n:
        issues.append({"id": "q6", "critical": True, "problem": "не указан объём выборки (q6)"})
    elif n < 10:
        issues.append({"id": "q6", "critical": True, "problem": f"выборка n = {n} < 10 — статистика ненадёжна"})
    obj = (fld.get("object", {}).get("value") or "").lower()
    if obj and any(w in obj for w in SAMPLE_WORDS) and not any(w in obj for w in PROCESS_WORDS):
        issues.append({"id": "object_as_sample", "critical": True,
                       "problem": "объект похож на выборку («обучающиеся/студенты/…» без «процесс/деятельность/"
                                  "система/формирование/обучение») — по ГОСТ объект исследования это процесс "
                                  "или явление, а контингент указывается в выборке"})
    if not plan.get("sample", {}).get("weeks"):
        issues.append({"id": "q7", "critical": False, "problem": "не указаны сроки в неделях (q7)"})
    for c in plan.get("conflicts", []):
        if c.get("type") != "расхождение":
            continue
        issues.append({"id": "conflict:" + c["field"], "critical": False,
                       "problem": f"ответ анкеты расходится с черновиком ({FIELD_TITLES[c['field']]}) — см. conflicts.md"})
    for s in plan.get("draft", {}).get("skipped", []):
        issues.append({"id": "draft", "critical": False,
                       "problem": f"черновик не прочитан: {s['path']} ({s['reason']})"})
    for v in validity(plan):
        if not v["ok"]:
            issues.append({"id": "v:" + v["id"], "critical": v["id"] in ("object_subject", "eg_kg"),
                           "problem": "чек-лист валидности: " + v["note"]})
    return {"ok": not [i for i in issues if i["critical"]], "issues": issues}


def _val(plan, key) -> str:
    return (plan["fields"].get(key, {}).get("value") or "").strip() or EMPTY


def _src(plan, key) -> str:
    f = plan["fields"].get(key, {})
    loc = f.get("loc") or ""
    return f" ({f.get('source')}, {loc})" if loc else f" ({f.get('source')})"


def _fl(plan: dict, key: str) -> str:
    v = _val(plan, key)
    return v if v == EMPTY else v + _src(plan, key)


VALIDITY = [
    ("object_subject", "Объект и предмет не совпадают дословно"),
    ("one_iv", "Одна независимая переменная (авторская методика)"),
    ("eg_kg", "ЭГ и КГ выделены и равноценны по возрасту/ступени"),
    ("pre_post", "Есть замер «до» и «после» на одних и тех же участниках"),
    ("scale_levels", "Шкала 1–5 и границы уровней заданы"),
    ("one_expert", "Один и тот же эксперт (или согласованная группа) на обоих срезах"),
]


def validity(plan: dict) -> list:
    f = plan["fields"]
    obj, sub = _norm(f["object"]["value"]), _norm(f["subject"]["value"])
    checks = {
        "object_subject": bool(obj) and bool(sub) and obj != sub and obj not in sub and sub not in obj,
        "one_iv": True,
        "eg_kg": plan["sample"].get("n", 0) >= 10,
        "pre_post": True,
        "scale_levels": True,
        "one_expert": bool(plan["sample"].get("experts")),
    }
    return [{"id": k, "ok": checks[k], "note": t} for k, t in VALIDITY]


def _stat_plan(plan: dict) -> list:
    return [
        ("Проверка распределений", "Шапиро–Уилк, Ливинь", "нормальность и однородность дисперсий"),
        ("Сопоставимость ЭГ/КГ до", "t-Стьюдента или U-Манна–Уитни", "различий нет (p > 0,05)"),
        ("Динамика внутри групп", "t-парный или T-Уилкоксона", "сдвиг «до → после» (p и размер эффекта)"),
        ("Сравнение ЭГ/КГ после", "t-Стьюдента или U-Манна–Уитни + d/r", "эффект программы"),
        ("Доли по уровням", "χ² Пирсона + СУП", "сдвиг распределения (критерий — по практике школы)"),
    ]


DISPLAY_STRIP = {
    "actual": r"Актуальность(?:\s+исследования)?\s*[.:]?\s*",
    "object": r"Объект(?:ом|а)?\s+исследования\s*[:.—–-]?\s*",
    "subject": r"Предмет(?:ом|а)?\s+исследования\s*[:.—–-]?\s*",
    "goal": r"Цель(?:ю|и)?\s+исследования\s*[:.—–-]?\s*",
    "hypothesis": r"Гипотеза(?:\s+исследования)?\s*[:.—–-]?\s*",
    "tasks": r"Задачи(?:\s+исследования)?\s*[.:]?\s*",
    "methods": r"Методы(?:\s+исследования)?\s*[.:]?\s*",
}


def _flv(plan: dict, key: str) -> str:
    v = _val(plan, key)
    if v == EMPTY:
        return v
    pat = DISPLAY_STRIP.get(key)
    if pat:
        v = re.sub(r"^" + pat, "", v, flags=re.I) or v
    if plan["fields"].get(key, {}).get("source", "") == "черновик":
        v = f"«{v.strip()}»"
    return v + _src(plan, key)


def design_md(plan: dict, lang: str = "ru", profile_note: str = "") -> str:
    f = plan["fields"]
    n = plan["sample"]["n"]
    weeks = plan["sample"].get("weeks")
    eg, kg = plan["sample"]["eg"], plan["sample"]["kg"]
    title = plan["topic"] or EMPTY
    val = validity(plan)
    obj_line = _flv(plan, "object") if f["object"]["value"] else (
        "НЕ НАЙДЕНО в черновике — вопрос автору: какой процесс или явление исследуется? "
        "(ответ q4 относится к выборке: возраст, учреждение, n)")
    smp = plan["sample"].get("text") or f"n = {n} (ЭГ {eg} чел., КГ {kg} чел.)"
    if lang == "zh":
        return _design_zh(plan, val)
    notes_line = ("Пометки: " + (profile_note + " " if profile_note else "") +
                  "цитаты черновика приведены дословно с указанием файла и места; "
                  "фрагменты, предложенные скиллом, помечены «(предложено скиллом)»; "
                  "пустые места — `___`, скилл их не заполняет.")
    lines = [
        f"# Замысел эксперимента: {title}", "",
        f"Сформировано: {plan['created']}. Источник: черновик "
        f"{', '.join(plan['draft']['files']) or 'не передан'}; "
        f"ответов анкеты: {sum(1 for v in plan['answers'].values() if str(v).strip())}/12.", "",
        notes_line, "",
        "Правило слияния: черновик главнее ответа анкеты. Ответ заполняет поле только там, "
        "где в черновике «не найдено»; если оба есть, в макет идёт цитата черновика, "
        "а ответ показан как уточнение или расхождение (см. conflicts.md).", "",
        "## 1. Рамка исследования", "",
        f"- Тема: {title}",
        f"- Актуальность: {_flv(plan, 'actual')}",
        f"- Объект исследования (процесс/явление): {obj_line}",
        f"- Предмет исследования: {_flv(plan, 'subject')}",
        f"- Цель: {_flv(plan, 'goal')}",
        f"- Гипотеза: {_flv(plan, 'hypothesis')}",
        f"- Задачи: {_flv(plan, 'tasks')}", "",
        "### 1.1 Переменные (предложено скиллом)", "",
        "| Тип | Переменная | Как фиксируется |", "|-----|------------|-----------------|",
        "| Независимая | Авторская методика (программа занятий в ЭГ) | факт участия в ЭГ |",
        "| Зависимая | Баллы критериев (мотивационный, когнитивный, операционально-деятельностный) | экспертная оценка 1–5 |",
        "| Контролируемые | Возраст, ступень обучения, преподаватель, объём часов | анкета участника, журнал занятий |", "",
        "## 2. Условия проведения эксперимента", "",
        f"- База: {_fl(plan, 'base')}",
        f"- Выборка (контингент): {smp}; "
        "сопоставимость обеспечивается одинаковыми возрастом/ступенью и одинаковым объёмом часов "
        "(предложено скиллом — проверить по журналу)",
        f"- Сроки: {weeks or EMPTY} нед.; этапы: констатирующий (недели 1–2) → "
        f"формирующий (недели 3–{max(3, (weeks or 3) - 2)}) → контрольный (последние 2 недели)",
        f"- Эксперты: {plan['sample'].get('experts') or EMPTY}",
        f"- Методы: {_flv(plan, 'methods')}",
        f"- Ограничения: {plan['sample'].get('constraints') or EMPTY}", "",
        "## 3. Критерии → показатели → уровни", "",
        "Приняты три критерия: мотивационный, когнитивный, операционально-деятельностный "
        "(предложено скиллом по методичке); показатели и границы уровней заданы в "
        "`config.json` → `criteria` и продублированы на листе «Критерии» в `data.xlsx`.", "",
        "Уровни: низкий (пороговый) 1,0–2,5; средний (повышенный) 2,6–3,9; "
        "высокий (продвинутый) 4,0–5,0.", "",
    ]
    ch1 = plan["draft"].get("chapter1") or {}
    terms = ch1.get("terms") or []
    if terms:
        lines += ["Кандидаты в понятийный аппарат из главы 1 (решение автора): "
                  + "; ".join(t["term"] for t in terms[:8]), ""]
    if ch1.get("titles"):
        lines += ["Параграфы главы 1 как кандидаты в блоки модели: "
                  + "; ".join(f"{t['num']}. {t['title']}" for t in ch1["titles"][:4]), ""]
    lines += [
        "## 4. Инструментарий", "",
        f"Инструмент: {plan.get('instrument') or '___'}",
        f"Замысел модели: {plan.get('model_idea') or '___'}", "",
        "## 5. Этапы и замеры", "",
        "| Этап | Что делается | Замер |", "|------|--------------|-------|",
        "| Констатирующий | диагностика ЭГ и КГ, проверка сопоставимости | «до» |",
        "| Формирующий | занятия по авторской методике в ЭГ; традиционные — в КГ | — |",
        "| Контрольный | повторная диагностика, сравнение срезов и групп | «после» |", "",
        "## 6. План статистики (предложено скиллом по методичке)", "",
        "| Задача | Критерий | Что проверяем |", "|-------|----------|----------------|",
    ]
    for task, crit, what in _stat_plan(plan):
        lines.append(f"| {task} | {crit} | {what} |")
    lines += ["", "Уровень значимости α = 0,05; p печатается с запятой; эффект — d или r.", "",
              "## 7. Чек-лист валидности", ""]
    for v in val:
        lines.append(f"- [{'x' if v['ok'] else ' '}] {v['note']}")
    lines += ["", "## 8. Ожидаемый результат", "",
              "Прирост баллов в ЭГ выше, чем в КГ; сдвиг долей в сторону среднего и высокого "
              "уровней; различия проверяются t/Манн–Уитни (динамика), χ² и СУП (уровни).", "",
              "## 9. Что оставлено автору", ""]
    missing = [k for k in FIELD_ORDER if not (f.get(k, {}).get("value") or "").strip()]
    lines.append("- Поля без источника: " + (", ".join(FIELD_TITLES[k] for k in missing) or "нет") + ".")
    div = [c for c in plan["conflicts"] if c.get("type") == "расхождение"]
    ref = [c for c in plan["conflicts"] if c.get("type") != "расхождение"]
    if div:
        lines.append("- Расхождения анкеты и черновика (нужно решение автора): " + ", ".join(
            FIELD_TITLES[c["field"]] for c in div) + " (см. conflicts.md).")
    if ref:
        lines.append(f"- Уточнения анкеты к цитатам черновика: {len(ref)} (в макет не подставлены, см. conflicts.md).")
    lines += ["- Пустые места помечены `___`; скилл их не придумывает.", ""]
    return "\n".join(lines)


def _design_zh(plan: dict, val: list) -> str:
    f = plan["fields"]
    s = plan["sample"]
    return "\n".join([
        f"# 实验构想（中文说明）：{plan['topic'] or EMPTY}", "",
        "本文件不是逐句翻译，而是按模块解释俄文文件 `design.md` 的用途和需要作者确认的地方。", "",
        "## 1. 研究框架", "主题、现实意义、研究对象、研究主题（предмет）、目的、假设、任务。"
        "带页码的文字是从草稿逐字引用的；标“не найдено”的是草稿里没有、需要作者补充的。", "",
        f"- 主题：{plan['topic'] or EMPTY}",
        f"- 研究对象（процесс/явление）：{_val(plan, 'object')}",
        f"- 目的：{_val(plan, 'goal')}",
        f"- 假设：{_val(plan, 'hypothesis')}", "",
        "## 2. 条件", f"样本（谁、年龄、机构）：{s.get('text') or '___'}；"
        f"周期 {s.get('weeks') or '___'} 周；专家：{s.get('experts') or '___'}。"
        "ЭГ 与 КГ 需在年龄、年级、课时上可比，这一点需按日志核对。", "",
        "## 3. 标准与指标", "动机、认知、操作活动三项标准；指标与等级界限在 config.json 的 criteria 中。", "",
        "## 4. 工具", f"{plan.get('instrument') or '___'}", "",
        "## 5. 三阶段", "确认阶段（前测）→ 形成阶段（实验教学）→ 对照阶段（后测）。", "",
        "## 6. 统计计划", "先做正态性与方差齐性检验，再按结果选择 t 或曼–惠特尼；"
        "组内动态用配对 t 或 Wilcoxon；等级分布用 χ² 与 СУП（按学派做法，需在文中注明）。", "",
        "## 7. 效度清单", *[f"- [{'x' if v['ok'] else ' '}] {v['note']}" for v in val], "",
        "## 8. 留给作者", "空字段用 `___` 标出；冲突与澄清见 `conflicts.md`。"
        "研究对象是过程或现象，q4 只决定样本。", "",
    ])


def source_extract_md(plan: dict) -> str:
    d = plan["draft"]
    out = ["# Цитаты черновика / 草稿原文", "",
           "Источник: " + (", ".join(d["files"]) or "черновик не передан") + ".", ""]
    for key in FIELD_ORDER:
        rec = d["intro"].get(key) or {}
        out.append(f"## {FIELD_TITLES[key]}")
        if rec.get("found"):
            out += [f"> {rec['value']}", "", f"— {rec['file']}, {rec['loc']}", ""]
        else:
            out += ["Не найдено в разделе «Введение».", ""]
        if rec.get("note"):
            out += [f"Примечание: {rec['note']}", ""]
    out += ["## Глава 1: структура", ""]
    ch1 = d.get("chapter1")
    if ch1 and ch1.get("found"):
        for t in ch1["titles"]:
            out.append(f"- {t['num']}. {t['title']} ({t['loc']})")
        if ch1.get("terms"):
            out += ["", "Термины-кандидаты: " + "; ".join(x["term"] for x in ch1["terms"][:10])]
    else:
        out.append("Глава 1 не найдена.")
    out.append("")
    return "\n".join(out)


def _plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return few
    return many


def conflicts_md(plan: dict) -> str:
    items = plan.get("conflicts") or []
    div = [c for c in items if c.get("type") == "расхождение"]
    ref = [c for c in items if c.get("type") != "расхождение"]
    out = ["# Расхождения и уточнения / 冲突与澄清", "",
           "Правило: черновик главнее ответа анкеты. Ответ заполняет поле только там, "
           "где в черновике «не найдено»; если оба есть, в макет идёт цитата черновика.", ""]
    if not items:
        out += ["Ни расхождений, ни уточнений нет.", ""]
    if div:
        out += [f"## Расхождения ({len(div)}): требует решения автора", ""]
        for c in div:
            out += [f"### {c['title']} ({c['field']}) — расхождение", "",
                    f"- Анкета: {c['answer']}",
                    f"- Черновик: «{c['draft']}» ({c['file']}, {c['loc']})",
                    f"- Вопрос автору: {c.get('question') or 'какой вариант рабочий?'}",
                    "- В design.md оставлена цитата черновика; ответ в макет не подставлен.", ""]
    if ref:
        out += [f"## Уточнения ({len(ref)}): суть не меняется", ""]
        for c in ref:
            out += [f"### {c['title']} ({c['field']}) — уточнение", "",
                    f"- Анкета: {c['answer']}",
                    f"- Черновик: «{c['draft']}» ({c['file']}, {c['loc']})",
                    "- Принят вариант черновика; ответ анкеты учтён как пояснение.", ""]
    missing = [k for k in FIELD_ORDER if not plan["fields"][k]["value"]]
    if missing:
        out += ["## Поля без источника", "",
                ", ".join(FIELD_TITLES[k] for k in missing) + " — оставлены в `___`, скилл их не придумывает.", ""]
    out += [f"**Итого: {len(div)} {_plural(len(div), 'расхождение', 'расхождения', 'расхождений')}, "
            f"{len(ref)} {_plural(len(ref), 'уточнение', 'уточнения', 'уточнений')}.**", ""]
    return "\n".join(out)


# --------------------------------------------------------------- сборка проекта
_SERVICE_TAIL_WORDS = frozenset("""
    на в во с со по для и или а но о об от до из к ко при без над под за про
    через между что чтобы как
""".split())
_SERVICE_TAIL_PHRASES = (
    ("на", "основе"), ("в", "соответствии"), ("в", "виде"), ("с", "целью"),
    ("в", "процессе"), ("на", "базе"), ("в", "результате"), ("не", "только"),
)


def _trim_service_tail(text: str) -> str:
    """Синхронно с schemes.trim_tail: «…флейте на основе» → «…флейте»."""
    words = str(text or "").rstrip(" ,;:.—-").split()
    changed = True
    while words and changed:
        changed = False
        low = [w.lower().strip("«»,;:.") for w in words]
        for ph in _SERVICE_TAIL_PHRASES:
            if len(words) >= len(ph) and tuple(low[-len(ph):]) == ph:
                words = words[:-len(ph)]
                changed = True
                break
        if changed:
            continue
        if low and low[-1] in _SERVICE_TAIL_WORDS and len(words) > 1:
            words = words[:-1]
            changed = True
    return " ".join(words).rstrip(" ,;:.—-")


def _short(text: str, limit: int = 170) -> str:
    t = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.-–—")
    cut = _trim_service_tail(cut)
    return (cut or t[:limit]) + "…"


def _task_steps(tasks: str, max_steps: int = 4, max_words: int = 8) -> list:
    parts = [p.strip(" .;") for p in re.split(r"(?:^|\s)\d+[.)]\s+", tasks or "") if p.strip(" .;")]
    if not parts:
        parts = [p.strip(" .;") for p in re.split(r"[;\n]", tasks or "") if p.strip(" .;")]
    steps = []
    for part in parts[:max_steps]:
        first = re.split(r"[,;:–—]", part)[0].strip()
        words = first.split()
        cut = len(words) > max_words
        if cut:
            first = " ".join(words[:max_words]).rstrip(" ,;:")
        first = _trim_service_tail(first)
        if cut:
            first = first.rstrip(" .;:") + "…"
        steps.append(first)
    return steps


def _nominative(phrase: str) -> str:
    """Грубое приведение первых двух слов к именительному падежу для «РЕЗУЛЬТАТ»."""
    words = phrase.split()
    for i in range(min(2, len(words))):
        w = words[i]
        low = w.lower()
        if low.endswith("ий"):
            words[i] = w[:-2] + "ия"
        elif low.endswith(("ых", "их")):
            words[i] = w[:-2] + "ие"
        elif low.endswith("ой"):
            words[i] = w[:-2] + "ая"
    return " ".join(words)


def _result_formula(goal: str) -> str:
    g = re.sub(r"\s+", " ", goal or "").strip()
    if not g:
        return ""
    m = re.search(r"программ\w*\s+формирования\s+([^.;]+)", g, re.I)
    if m:
        core = re.split(r"\s+(?:на основе|для|с целью|в процессе)\s+", m.group(1))[0]
        core = " ".join(core.split()[:8]).rstrip(" ,;:–—")
        core = _nominative(core)
        first = core.split()[0].lower() if core.split() else ""
        if first.endswith(("ая", "яя")):
            adj = "Сформированная"
        elif first.endswith(("ое", "ее")):
            adj = "Сформированное"
        else:
            adj = "Сформированные"
        return adj + " " + core
    first = re.split(r"[.;]", g)[0]
    return _short(first, 80)


def _instrument_prep(*texts) -> str:
    """Инструмент для фраз «игре на …»: из темы/цели/объекта; пусто — если неизвестен."""
    blob = " ".join(x or "" for x in texts).lower()
    patterns = (
        (r"бамбуков\w*\s+флейт|дицзы|dizi", "бамбуковой флейте"),
        (r"флейт", "флейте"),
        (r"фортепиано|пианино|роял", "фортепиано"),
        (r"скрипк", "скрипке"),
        (r"виолончел", "виолончели"),
        (r"гитар", "гитаре"),
        (r"саксофон", "саксофоне"),
        (r"кларнет", "кларнете"),
        (r"баян|аккордеон", "баяне"),
        (r"домр", "домре"),
    )
    for rx, prep in patterns:
        if re.search(rx, blob):
            return prep
    return ""


def write_project(plan: dict, outdir: str, lang: str = "both",
                  profile: str = "dukhovye") -> dict:
    from . import project, schemes, theme
    os.makedirs(outdir, exist_ok=True)
    project.init_project(outdir, profile=profile, lang=lang, n_demo=0, demo=False,
                         title=plan["topic"])
    cfg_path = os.path.join(outdir, "config.json")
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    cfg["source"] = {"draft": plan["draft"]["files"], "created": plan["created"],
                     "fields": {k: {"source": v["source"], "loc": v["loc"]}
                                for k, v in plan["fields"].items()}}
    cfg["hypothesis"] = plan["fields"]["hypothesis"]["value"]
    cfg["object"] = plan["fields"]["object"]["value"]
    cfg["subject"] = plan["fields"]["subject"]["value"]
    cfg["goal_text"] = plan["fields"]["goal"]["value"]
    cfg["base"] = plan["fields"]["base"]["value"]
    cfg["sample"] = plan["sample"]
    cfg["plan_terms"] = [t["term"] for t in (plan["draft"].get("chapter1") or {}).get("terms", [])][:10]
    json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    model_path = os.path.join(outdir, "model.json")
    model = json.load(open(model_path, encoding="utf-8"))
    blocks = {b.get("id") or b.get("type"): b for b in model["blocks"]}
    goal = plan["fields"]["goal"]["value"]
    notes = []
    if goal:
        # цель показываем целиком: смысловой хвост «на основе идей…» не отрезаем;
        # при нехватке места fit_text сделает эллипсис в середине
        full_goal = re.sub(r"\s+", " ", goal).strip()
        blocks["goal"]["goal"] = "ЦЕЛЬ: " + full_goal
    # источники целевого блока не заменяются: соцзаказ / ФГОС ВО / профстандарт
    titles = [f"{t['num']}. {t['title']}" for t in
              ((plan["draft"].get("chapter1") or {}).get("titles") or [])][:3]
    if titles:
        blocks["concept"]["left_lines"] = titles
    tasks = plan["fields"]["tasks"]["value"]
    steps = _task_steps(tasks)
    if steps:
        blocks["algo"]["steps"] = steps
        notes.append(("Шаги алгоритма — первые клаузы задач", "; ".join(steps), tasks))
    formula = _result_formula(goal)
    if formula:
        blocks["result"]["result"] = "РЕЗУЛЬТАТ: " + formula
        notes.append(("Результат — формула из цели (гипотеза в схему не входит)", formula, goal))
    prep = _instrument_prep(plan.get("topic"), goal, plan["fields"]["object"]["value"])
    cond = blocks.get("cond") or {}
    items = cond.get("items") or []
    if prep and items and items[0].startswith("Обеспечение содержания обучения"):
        items[0] = f"Обеспечение содержания обучения игре на {prep}"
        cond["items"] = items
        cfg["instrument"] = prep
        json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(model, open(model_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    theme.setup(lang)
    sch = os.path.join(outdir, "schemes")
    os.makedirs(sch, exist_ok=True)
    schemes.build_model(model, os.path.join(sch, "00_model"), lang=lang)
    schemes.build_flow(os.path.join(sch, "00_flow"), lang=lang)
    schemes.build_comparison(os.path.join(sch, "00_comparison"), lang=lang)
    notes_path = os.path.join(outdir, "notes.md")
    lines = ["# Заметки к схеме модели / 模型图说明", "",
             "Схема заполняется по правилам: целевой блок — штатные источники + «ЦЕЛЬ»; "
             "алгоритмический — первые клаузы задач; результат — короткая формула из цели "
             "(гипотеза в схему не входит).", ""]
    if notes:
        lines += ["## Что сокращено и почему", ""]
        for title, shown, full in notes:
            lines += [f"- **{title}.** В схеме: «{shown}»", f"  - Полный текст: {full}"]
        lines.append("")
    if schemes.LAYOUT_ISSUES:
        lines += ["## Переполнения текста", ""]
        for it in schemes.LAYOUT_ISSUES:
            if it.get("mode") == "middle":
                lines.append(f"- Блок «{it['block']}»: эллипсис в середине при {it['size']} pt — "
                             f"голова и хвост цели сохранены.")
            else:
                lines.append(f"- Блок «{it['block']}»: текст сокращён «…» при {it['size']} pt "
                             f"(потребовался бы кегль ниже 6,0 pt).")
        lines.append("")
    else:
        lines += ["## Переполнения текста", "", "Нет: весь текст уложен без потери содержания.", ""]
    with open(notes_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return {"config": cfg_path, "model": model_path, "notes": notes_path,
            "schemes": [os.path.join(sch, n + ".png") for n in
                        ("00_model", "00_flow", "00_comparison")]}


def run_plan(topic: str = "", draft=(), answers_path: str = "", interactive: bool = False,
             lang: str = "both", out: str = "plan", check: bool = False,
             profile: str = "dukhovye") -> int:
    answers = {}
    if answers_path:
        answers = load_answers(answers_path)
    if interactive:
        answers = ask_interactive(answers)
    paths = [p.strip().strip('"') for p in (draft or []) if str(p).strip()]
    for p in paths:
        if p and not os.path.exists(p):
            print(f"[план] предупреждение: черновик не найден — {p}")
    plan = build_plan(topic, answers, paths)
    outdir = out or "plan"
    os.makedirs(outdir, exist_ok=True)
    json.dump(plan, open(os.path.join(outdir, "plan.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    with open(os.path.join(outdir, "source_extract.md"), "w", encoding="utf-8") as f:
        f.write(source_extract_md(plan))
    with open(os.path.join(outdir, "conflicts.md"), "w", encoding="utf-8") as f:
        f.write(conflicts_md(plan))
    used_profile = profile or "dukhovye"
    profile_note = ""
    if not profile:
        profile_note = ("Профиль не указан — взят dukhovye (духовые). Если тема другая, "
                        "повторите с --profile klavishnye|smyчkovye|vokal|obshcheped.")
    with open(os.path.join(outdir, "design.md"), "w", encoding="utf-8") as f:
        f.write(design_md(plan, "ru", profile_note=profile_note))
    with open(os.path.join(outdir, "design.zh.md"), "w", encoding="utf-8") as f:
        f.write(design_md(plan, "zh", profile_note=profile_note))
    if not any(str(v).strip() for v in answers.values()):
        with open(os.path.join(outdir, "questions.md"), "w", encoding="utf-8") as f:
            f.write(questions_md())
        with open(os.path.join(outdir, "questions.json"), "w", encoding="utf-8") as f:
            json.dump({"version": VERSION, "questions": QUESTIONS}, f,
                      ensure_ascii=False, indent=2)
    paths_out = write_project(plan, outdir, lang=lang, profile=used_profile)

    fld = plan["fields"]
    filled = sum(1 for k in FIELD_ORDER if fld[k]["value"])
    print(f"план: {os.path.abspath(outdir)}")
    print(f"  тема: {plan['topic'] or EMPTY}")
    if profile_note:
        print(f"  [!] {profile_note}")
    print(f"  полей с источником: {filled}/{len(FIELD_ORDER)}; "
          f"конфликтов: {len(plan['conflicts'])}; "
          f"черновиков прочитано: {len(plan['draft']['files'])}")
    print("  файлы: plan.json, source_extract.md, design.md, design.zh.md, conflicts.md, "
          "config.json, model.json, data.xlsx, schemes/")
    for s in plan["draft"].get("skipped", []):
        print(f"  [!] черновик не прочитан: {s['path']} — {s['reason']}")
    issues = plan["check"]["issues"]
    for i in issues:
        print(f"  [{'!' if i['critical'] else '-'}] {i['problem']}")
    if plan["check"]["ok"]:
        print("  проверка: критичных пустых полей нет")
    elif not check:
        print("  проверка: есть критичные пустые поля (запустите с --check для кода выхода 1)")
    return 0 if (plan["check"]["ok"] or not check) else 1
