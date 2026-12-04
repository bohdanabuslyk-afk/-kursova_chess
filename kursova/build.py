"""Збирання курсової: python kursova/build.py [сторінок рисунків таблиць]

Створює kursova/out/kursova_raw.docx та kursova/out/zavdannia_raw.docx; далі їх відкриває Word
(kursova/word.ps1): оновлює зміст і зберігає готові .docx та .pdf.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docx_builder import Doc, para, runs  # noqa: E402
import tekst  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "out"

STUDENT = "Буслик Богдана"
STUDENT_SHORT = "Буслик Б."
GROUP = "ФЕІ-25с"
SUPERVISOR = "проф. Оленич І. Б."
SUPERVISOR_FULL = "Оленич Ігор Богданович"
TOPIC = "Розроблення шахової гри з використанням великих мовних моделей"
YEAR = "2026"


class Writer:
    """Два проходи: перший рахує номери, другий пише документ."""

    def __init__(self, doc: Doc | None, labels: dict, cites: list[str], counts: dict) -> None:
        self.doc, self.labels, self.cites, self.counts = doc, labels, cites, counts
        self.chapter = 0
        self.n = {"fig": 0, "tab": 0, "eq": 0}
        self.app_letter = None
        self.stats = {"fig": 0, "tab": 0}

    # ---------- текст і посилання
    def fmt(self, text: str) -> str:
        def cite(m):
            keys = [k.strip().lstrip("@") for k in m.group(1).split(";")]
            nums = []
            for k in keys:
                if k not in tekst.SOURCES:
                    raise KeyError(f"немає джерела {k}")
                if k not in self.cites:
                    self.cites.append(k)
                nums.append(self.cites.index(k) + 1)
            return "[" + ", ".join(str(x) for x in sorted(nums)) + "]"
        text = re.sub(r"\[(@[^\]]+)\]", cite, text)
        text = re.sub(r"\{(fig|tab|eq):(\w+)\}", lambda m: self.labels.get(m.group(0), "?"), text)
        text = re.sub(r"\{app:(\w+)\}", lambda m: m.group(1), text)
        for k, v in self.counts.items():
            text = text.replace("{" + k + "}", str(v))
        return text

    def _num(self, kind: str, key: str) -> str:
        if self.app_letter:
            self.n[kind] += 1
            num = f"{self.app_letter}.{self.n[kind]}"
        else:
            self.n[kind] += 1
            num = f"{self.chapter}.{self.n[kind]}"
        self.labels["{" + kind + ":" + key + "}"] = num
        if kind in self.stats:
            self.stats[kind] += 1
        return num

    # ---------- структура
    def h1(self, text: str) -> None:
        if text.startswith("РОЗДІЛ"):
            self.chapter += 1
            self.n = {"fig": 0, "tab": 0, "eq": 0}
        if self.doc:
            self.doc.p(text, "Heading1")

    def h2(self, text: str) -> None:
        if self.doc:
            self.doc.p(text, "Heading2")

    def h3(self, text: str) -> None:
        if self.doc:
            self.doc.p(text, "Heading3")

    def p(self, text: str, indent: bool = True) -> None:
        text = self.fmt(text)
        if self.doc:
            self.doc.p(text, None if indent else "Plain", "" if indent else '<w:jc w:val="both"/>')

    def li(self, items: list[str], numbered: bool = False) -> None:
        for i, item in enumerate(items, 1):
            mark = f"{i}) " if numbered else "– "
            self.p(mark + item)

    def fig(self, key: str, path: str, width: float, caption: str, app: str | None = None) -> None:
        num = self._num("fig", key)
        if self.doc:
            self.doc.image(ROOT / path, width)
            self.doc.p(f"Рисунок {num} – {caption}", "FigCaption")

    def tab(self, key: str, caption: str, rows, widths, align=None) -> None:
        num = self._num("tab", key)
        rows = [[self.fmt(c) for c in r] for r in rows]
        if self.doc:
            self.doc.p(f"Таблиця {num} – {caption}", "TabCaption")
            self.doc.table(rows, widths, align=align)

    def eq(self, key: str, formula: str) -> None:
        num = self._num("eq", key)
        if self.doc:
            self.doc.p(f"\t{formula}\t({num})", "Formula")

    def code_from(self, file: str, start: str, end: str) -> None:
        src = (ROOT / file).read_text(encoding="utf-8").splitlines()
        i = next(k for k, l in enumerate(src) if l.startswith(start))
        j = next(k for k, l in enumerate(src) if k > i and l.startswith(end))
        lines = src[i:j]
        while lines and not lines[-1].strip():
            lines.pop()
        if self.doc:
            for line in lines:
                self.doc.raw(para(runs(line or " ", font="Courier New", size=18), "Code"))
            self.doc.empty()

    def app(self, letter: str, title: str) -> None:
        self.app_letter = letter
        self.n = {"fig": 0, "tab": 0, "eq": 0}
        self.counts["APPS_LIST"] = self.counts.get("APPS_LIST", "")
        if self.doc:
            self.doc.p(f"ДОДАТОК {letter}", "Heading1")
            self.doc.center(title, bold=True, after=360)


# ---------------------------------------------------------------- титульний аркуш
def title_page(d: Doc) -> None:
    for t in ("МІНІСТЕРСТВО ОСВІТИ І НАУКИ УКРАЇНИ", "ЛЬВІВСЬКИЙ НАЦІОНАЛЬНИЙ УНІВЕРСИТЕТ ІМЕНІ ІВАНА ФРАНКА"):
        d.center(t, bold=True)
    d.center("Факультет електроніки та комп’ютерних технологій")
    d.center("Кафедра радіоелектронних і комп’ютерних систем")
    d.empty(3)
    d.center("КУРСОВА РОБОТА", bold=True, size=32)
    d.center("на тему:", after=120)
    d.center(f"«{TOPIC}»", bold=True)
    d.empty(2)
    right = '<w:spacing w:after="0"/><w:ind w:left="4536" w:firstLine="0"/><w:jc w:val="left"/>'
    for t in (f"Виконала: студентка {GROUP.split('-')[1][0]} курсу" if False else "Виконала: студентка групи " + GROUP,
              "спеціальності 122 «Комп’ютерні науки»",
              STUDENT,
              "",
              "Науковий керівник:",
              SUPERVISOR,
              "",
              "Національна шкала ________________",
              "Кількість балів: ______ Оцінка ECTS: ____",
              "",
              "Члени комісії:",
              "____________  ____________________",
              "    (підпис)          (прізвище, ініціали)",
              "____________  ____________________",
              "____________  ____________________"):
        d.raw(para(runs(t, size=26 if "(" in t and "підпис" in t else None), "Plain", right))
    d.empty(1)
    d.center(f"Львів – {YEAR}")


def front_matter(d: Doc, counts: dict, refs: int) -> None:
    d.p("АНОТАЦІЯ", "HeadingNoToc")
    d.p(f"Буслик Б. {TOPIC}. Курсова робота. Львів : ЛНУ імені Івана Франка, {YEAR}. "
        f"{counts['PAGES']} с., {counts['FIGS']} рис., {counts['TABLES']} табл., {refs} джерел, 2 додатки.")
    d.p("Мета роботи – розроблення шахової гри у формі вебзастосунку, у якій велика мовна модель виступає суперником "
        "і тренером, а правильність гри гарантується програмною перевіркою за правилами шахів.")
    d.p("Проаналізовано алгоритми комп’ютерних шахів, можливості та обмеження великих мовних моделей. Розроблено "
        "клієнт-серверний застосунок мовами Python і JavaScript із власним шаховим рушієм (негамакс з альфа-бета "
        "відсіканням, п’ять рівнів складності), відтворюваним аналізом ходів і модулем мовної моделі, у якому кожен "
        "запропонований моделлю хід перевіряється правилами гри. Користувач може обирати колір і складність, робити "
        "ходи мишею, переглядати запис партії та отримувати пояснення природною мовою. Експериментально показано, що "
        "рівні складності впорядковані за силою, а модель gemini-3.5-flash-lite дає легальний хід з першої спроби в 39 "
        "випадках із 40 за повного захисту від нелегальних ходів.")
    d.p("Ключові слова: " + tekst.KEYWORDS_UA + ".")
    d.center("ABSTRACT", bold=True, before=360, after=360)
    d.p(f"Buslyk B. Development of a Chess Game Using Large Language Models. Course work. Lviv : Ivan Franko National "
        f"University of Lviv, {YEAR}. {counts['PAGES']} p., {counts['FIGS']} fig., {counts['TABLES']} tables, {refs} references, 2 appendices.")
    d.p("The work presents a web chess application in which a large language model acts as an opponent and a coach "
        "while every move it proposes is validated against the rules of chess. The application includes a custom "
        "alpha-beta chess engine with five difficulty levels, reproducible move analysis, and natural-language "
        "explanations grounded in engine facts.")
    d.p("Keywords: " + tekst.KEYWORDS_EN + ".")
    d.p("ЗМІСТ", "HeadingNoToc")
    d.toc()


def abbreviations(d: Doc) -> None:
    d.p("ПЕРЕЛІК УМОВНИХ ПОЗНАЧЕНЬ, СИМВОЛІВ, СКОРОЧЕНЬ І ТЕРМІНІВ", "Heading1")
    d.table([[a, b] for a, b in tekst.ABBREVIATIONS], [1.4, 8.6], header=False, size=28)


def sources(d: Doc, cites: list[str]) -> None:
    d.p("СПИСОК ВИКОРИСТАНИХ ДЖЕРЕЛ", "Heading1")
    for i, key in enumerate(cites, 1):
        d.p(f"{i}. {tekst.SOURCES[key]}", None, '<w:jc w:val="left"/>')


def build(counts: dict) -> dict:
    # прохід 1: номери рисунків, таблиць і порядок джерел
    labels, cites = {}, []
    w = Writer(None, labels, cites, dict(counts))
    tekst.write(w)
    unused = set(tekst.SOURCES) - set(cites)
    if unused:
        raise SystemExit(f"Джерела без посилань у тексті: {unused}")
    stats = {"FIGS": w.stats["fig"], "TABLES": w.stats["tab"] + 0, "REFS": len(cites)}
    counts = {**counts, **stats}
    # прохід 2: документ
    d = Doc()
    title_page(d)
    front_matter(d, counts, len(cites))
    d.section_break(header=False)
    abbreviations(d)
    w = Writer(d, labels, [], counts)
    w.cites = list(cites)
    body_start = len(d.body)
    tekst_write_with_sources(w, d, cites)
    OUT.mkdir(exist_ok=True)
    d.save(OUT / "kursova_raw.docx")
    return counts


def tekst_write_with_sources(w: Writer, d: Doc, cites: list[str]) -> None:
    """Текст до додатків, потім список джерел, потім додатки."""
    real_app = w.app

    def app(letter, title):
        if not getattr(w, "_sources_done", False):
            sources(d, cites)
            w._sources_done = True
        real_app(letter, title)
    w.app = app
    tekst.write(w)


# ---------------------------------------------------------------- завдання
def assignment() -> None:
    d = Doc()
    d.center("ЛЬВІВСЬКИЙ НАЦІОНАЛЬНИЙ УНІВЕРСИТЕТ ІМЕНІ ІВАНА ФРАНКА", bold=True)
    d.center("Факультет електроніки та комп’ютерних технологій")
    d.center("Кафедра радіоелектронних і комп’ютерних систем")
    d.center("Спеціальність 122 «Комп’ютерні науки»", after=240)
    right = '<w:ind w:left="5103" w:firstLine="0"/><w:jc w:val="left"/>'
    for t in ("ЗАТВЕРДЖУЮ", "Завідувач кафедри", "____________ ______________", "«___» ____________ 2026 р."):
        d.raw(para(runs(t), "Plain", right))
    d.center("ЗАВДАННЯ", bold=True, before=240)
    d.center("НА КУРСОВУ РОБОТУ СТУДЕНТЦІ", bold=True)
    d.center("Буслик Богдані", after=240)
    items = [
        f"1. Тема роботи: «{TOPIC}».",
        f"Науковий керівник роботи: {SUPERVISOR_FULL}, професор.",
        "2. Строк подання студенткою роботи: «___» ____________ 2026 р.",
        "3. Вихідні дані до роботи: правила гри в шахи FIDE; бібліотека python-chess; документація OpenAI-сумісного "
        "API мовних моделей; вимоги до застосунку: вибір кольору й рівня складності, ходи мишею, запис і аналіз ходів.",
        "4. Зміст роботи (перелік питань, які потрібно розробити): аналіз алгоритмів комп’ютерних шахів і можливостей "
        "великих мовних моделей; проєктування архітектури застосунку; реалізація шахового рушія, аналізу ходів, модуля "
        "мовної моделі та інтерфейсу користувача; тестування й експериментальне оцінювання.",
        "5. Перелік графічного матеріалу: схема архітектури застосунку; алгоритм отримання ходу від мовної моделі; "
        "знімки екрана інтерфейсу.",
        "6. Дата видачі завдання: «___» ____________ 2026 р.",
    ]
    for t in items:
        d.raw(para(runs(t), "Plain", '<w:jc w:val="both"/>'))
    d.center("КАЛЕНДАРНИЙ ПЛАН", bold=True, before=240, after=120)
    d.table([["№", "Назва етапів роботи", "Строк виконання", "Примітка"],
             ["1", "Аналіз предметної області, підбір джерел", "", ""],
             ["2", "Формулювання вимог і проєктування архітектури", "", ""],
             ["3", "Реалізація правил гри, рушія та інтерфейсу", "", ""],
             ["4", "Реалізація аналізу ходів і модуля мовної моделі", "", ""],
             ["5", "Тестування та експериментальне оцінювання", "", ""],
             ["6", "Оформлення пояснювальної записки", "", ""],
             ["7", "Захист курсової роботи", "", ""]], [0.7, 5.5, 2, 1.8], align=["center", "left", "center", "left"])
    for t in ("", f"Студентка  ____________  {STUDENT_SHORT}", "", f"Науковий керівник  ____________  {SUPERVISOR.replace('проф. ', '')}"):
        d.raw(para(runs(t), "Plain"))
    d.save(OUT / "zavdannia_raw.docx", last_header=False)


if __name__ == "__main__":
    counts = {"PAGES": 0, "FIGS": 0, "TABLES": 0, "REFS": 0}
    if len(sys.argv) > 1:
        counts["PAGES"] = int(sys.argv[1])
    result = build(counts)
    assignment()
    print(json.dumps(result, ensure_ascii=False))
