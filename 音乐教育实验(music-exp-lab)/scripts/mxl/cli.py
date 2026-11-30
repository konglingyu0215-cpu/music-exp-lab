# -*- coding: utf-8 -*-
"""命令行入口：plan / init / stats / figures / schemes / docx / all。"""
from __future__ import annotations
import argparse
import json
import os
import sys
from types import SimpleNamespace

from . import project as _proj, theme


def _ctx(projdir: str):
    from . import project
    cfg = project.load_project(projdir)
    return SimpleNamespace(dir=projdir, cfg=cfg, lang=cfg["lang"])


def cmd_init(a):
    from . import project
    out = project.init_project(a.out, profile=a.profile, lang=a.lang, n_demo=a.n,
                               seed=a.seed, title=a.title, demo=not a.no_demo)
    print(f"готово: {os.path.abspath(out)}")
    print("  config.json  — тема, показатели, язык")
    print("  model.json   — скелет модели (6 блоков)")
    print("  data.xlsx    — таблица для заполнения + лист «Критерии»")
    return 0


NO_DATA_MSG = ("Данные не заполнены: заполните лист «Данные» (группы ЭГ/КГ) "
               "и повторите.")


def _data_ready(cfg: dict) -> bool:
    rows = cfg.get("_rows") or []
    groups = {str(r.get("group") or "") for r in rows}
    return bool(rows) and {"ЭГ", "КГ"} <= groups


def cmd_stats(a):
    from . import stats as st
    ctx = _ctx(a.dir)
    if not _data_ready(ctx.cfg) and not getattr(a, "allow_empty", False):
        print(NO_DATA_MSG)
        return 2
    res = st.analyse(ctx.cfg, force_nonparam=a.nonparam,
                     include_phi=getattr(a, "phi", False))
    os.makedirs(f"{ctx.dir}/out", exist_ok=True)
    st.save(res, f"{ctx.dir}/out/stats.json")
    md = st.to_markdown(res, ctx.cfg)
    with open(f"{ctx.dir}/out/stats.md", "w", encoding="utf-8") as f:
        f.write(md)
    print(md[:1500])
    issues = st.validate(res)
    for msg in issues:
        print(f"[проверка] {msg}")
    print(f"\n→ {ctx.dir}/out/stats.json, out/stats.md")
    return 0


def cmd_figures(a):
    from . import figures
    ctx = _ctx(a.dir)
    if not _data_ready(ctx.cfg) and not getattr(a, "allow_empty", False):
        print(NO_DATA_MSG)
        return 2
    stats = json.load(open(f"{ctx.dir}/out/stats.json", encoding="utf-8"))
    theme.setup(ctx.lang)
    figs = figures.build_all(ctx, stats)
    json.dump(figs, open(f"{ctx.dir}/out/figures.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    for f in figs:
        print(f"  {f['name']:14s} {f['caption_ru']}")
    print(f"→ {len(figs)} рисунков в {ctx.dir}/fig")
    return 0


def cmd_schemes(a):
    from . import schemes
    ctx = _ctx(a.dir)
    theme.setup(ctx.lang)
    os.makedirs(f"{ctx.dir}/fig", exist_ok=True)
    model = json.load(open(f"{ctx.dir}/model.json", encoding="utf-8"))
    m = schemes.build_model(model, f"{ctx.dir}/fig/00_model", lang=ctx.lang)
    fl = schemes.build_flow(f"{ctx.dir}/fig/00_flow", lang=ctx.lang)
    cp = schemes.build_comparison(f"{ctx.dir}/fig/00_comparison", lang=ctx.lang)
    json.dump({"model": m, "flow": fl, "comparison": cp},
              open(f"{ctx.dir}/out/schemes.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("→ fig/00_model.png, fig/00_flow.png, fig/00_comparison.png")
    return 0


def cmd_docx(a):
    from . import docxgen
    from . import stats as stats_mod
    ctx = _ctx(a.dir)
    stats = json.load(open(f"{ctx.dir}/out/stats.json", encoding="utf-8"))
    figs = json.load(open(f"{ctx.dir}/out/figures.json", encoding="utf-8"))
    sch = json.load(open(f"{ctx.dir}/out/schemes.json", encoding="utf-8"))
    out = a.out or f"{ctx.dir}/out/Глава_3.docx"
    docxgen.build(ctx.cfg, stats, figs, out, lang=ctx.lang,
                  model_files=sch["model"], flow_files=sch["flow"],
                  comp_files=sch["comparison"],
                  captions=getattr(a, "captions", "gost"))
    for msg in stats_mod.validate(stats):
        print(f"[проверка] {msg}")
    print(f"→ {out}")
    return 0


def cmd_plan(a):
    from . import plan as plan_mod
    drafts = [x for x in (a.draft or "").split(",") if x.strip()]
    return plan_mod.run_plan(topic=a.topic or "", draft=drafts,
                             answers_path=a.answers or "", interactive=a.interactive,
                             lang=a.lang, out=a.out or "plan", check=a.check,
                             profile=a.profile or "")


def cmd_all(a):
    for fn in (cmd_stats, cmd_schemes, cmd_figures, cmd_docx):
        rc = fn(a)
        if rc:
            return rc
    print("\nготово. Проверьте:")
    print(f"  {a.dir}/data.xlsx      — данные и лист «Критерии» (критерий → показатель → уровень)")
    print(f"  {a.dir}/out/stats.md   — статистика")
    print(f"  {a.dir}/fig/*.png      — рисунки (300 dpi, есть .svg/.pdf)")
    print(f"  {a.dir}/out/*.docx     — глава")
    return 0


def main(argv=None):
    from . import theme as _t
    ap = argparse.ArgumentParser(prog="music-exp-lab",
                                 description="Музыкально-педагогический эксперимент: расчёт, графики, Word")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="создать проект (config.json + data.xlsx + model.json)")
    p.add_argument("--out", required=True)
    p.add_argument("--profile", default="dukhovye", choices=["dukhovye", "klavishnye", "smychkovye", "vokal", "obshcheped"])
    p.add_argument("--lang", default="both", choices=list(_t.LANGS))
    p.add_argument("--n", type=int, default=24, help="число участников демо-данных")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--title", default="")
    p.add_argument("--no-demo", action="store_true", help="пустая таблица без демо-данных")
    p.set_defaults(func=cmd_init)

    for name, func, help_ in (("stats", cmd_stats, "статистика"),
                              ("figures", cmd_figures, "графики"),
                              ("schemes", cmd_schemes, "модель и схемы"),
                              ("docx", cmd_docx, "глава Word"),
                              ("all", cmd_all, "всё подряд")):
        q = sub.add_parser(name, help=help_)
        q.add_argument("--dir", required=True)
        q.add_argument("--out", default=None)
        q.add_argument("--nonparam", action="store_true", help="всегда непараметрические критерии")
        q.add_argument("--phi", action="store_true",
                       help="добавить φ* Фишера к χ² (по умолчанию только χ²)")
        q.add_argument("--captions", default="gost", choices=["gost", "school", "short"],
                       help="стиль подписей таблиц и рисунков")
        q.add_argument("--allow-empty", action="store_true",
                       help="продолжить на пустом data.xlsx (отладка)")
        q.set_defaults(func=func)

    q = sub.add_parser("plan", help="замысел: тема + черновик + анкета → план, design.md, config.json")
    q.add_argument("--topic", default="", help="тема исследования")
    q.add_argument("--draft", default="", help="путь(и) к черновику .docx/.pdf через запятую")
    q.add_argument("--answers", default="", help="answers.json с ответами анкеты")
    q.add_argument("--interactive", action="store_true", help="задать 12 вопросов в консоли")
    q.add_argument("--lang", default="both", choices=list(_t.LANGS))
    q.add_argument("--out", default="plan", help="каталог результата (по умолчанию ./plan)")
    q.add_argument("--check", action="store_true", help="вернуть код 1, если критичные поля пусты")
    q.add_argument("--profile", default="", choices=list(_proj.PROFILES),
                   help="профиль показателей (по умолчанию dukhovye)")
    q.set_defaults(func=cmd_plan)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
