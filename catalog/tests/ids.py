"""ID 검사: 매핑(notes/FEATURE_MAP.md)과 테스트 주석의 기능 ID · 테스트 ID가 맞는지 본다.

find_errors()는 글(text)만 받아 오류 목록을 돌려준다. 파일은 read_files()가 읽는다.
ID 형식은 CLAUDE.md 「기능 ID와 테스트 ID」를 따른다.
"""

import ast
import re
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
NAMES_ONLY = 1  # 문제 1의 테스트에는 ID 주석이 없고 고칠 수 없다. 테스트 이름이 있는지만 본다.

DOMAIN = "CATALOG|PRICING|PICKUP|COMMON"
FEATURE_ID = re.compile(rf"F-({DOMAIN})-(\d{{3}})", re.ASCII)
TEST_ID = re.compile(rf"T-({DOMAIN})-(\d{{3}})-(?:FUNC|REG|INT|PERF)-\d{{3}}", re.ASCII)
SECTION = re.compile(r"## 문제 (\d+)\s*")
# 기능: <기능 이름> (P4) · F-… · T-…   (번호는 없어도 된다)
COMMENT = re.compile(r"#\s*기능:\s*(?P<name>.+?)(?:\s*\((?P<number>[A-Z]+\d*)\))?\s+·\s+(?P<feature>F-\S+)\s+·\s+(?P<test>T-\S+)")


def parse_map(text):
    """(행 목록, 오류 목록). 행 = {problem, feature, name, tests: [(테스트 ID, 테스트 이름)], number}"""
    rows, errors, problem = [], [], None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("## "):
            section = SECTION.fullmatch(line)
            problem = int(section.group(1)) if section else None
            continue
        if problem is None or not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells[0] == "기능 ID" or all(re.fullmatch(r":?-+:?", cell) for cell in cells):
            continue
        if len(cells) != 5:
            errors.append(f"매핑 문제 {problem}: 칸이 5개가 아니다 — {line}")
            continue
        feature, name, _, test_cell, number = cells
        tests = []
        for part in filter(None, (p.strip() for p in test_cell.split("<br>"))):
            pair = re.fullmatch(r"(\S+) → (\w+)", part)
            if pair:
                tests.append(pair.groups())
            else:
                errors.append(f"매핑 {feature}: 테스트 칸은 「ID → 이름」이어야 한다 — {part}")
        rows.append({"problem": problem, "feature": feature, "name": name, "tests": tests, "number": number})
    return rows, errors


def id_errors(where, feature, test=None):
    """ID의 형식과, 테스트 ID의 영역 · 번호가 기능 ID와 같은지."""
    errors = []
    feature_match = FEATURE_ID.fullmatch(feature)
    if not feature_match:
        errors.append(f"{where}: 기능 ID 형식이 틀렸다 — {feature}")
    if test is not None:
        test_match = TEST_ID.fullmatch(test)
        if not test_match:
            errors.append(f"{where}: 테스트 ID 형식이 틀렸다 — {test}")
        elif feature_match and test_match.groups() != feature_match.groups():
            errors.append(f"{where}: 테스트 ID {test}의 영역 · 번호가 기능 ID {feature}와 다르다")
    return errors


def parse_tests(source):
    """[(테스트 이름, 바로 위 주석 또는 "")] — 데코레이터가 있으면 그 위의 주석도 본다."""
    lines = source.splitlines()
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            starts = {node.lineno, *(d.lineno for d in node.decorator_list)}
            above = [lines[n - 2].strip() for n in sorted(starts) if n >= 2]
            found.append((node.name, next((line for line in above if line.startswith("#")), "")))
    return found


def map_errors(rows):
    """매핑 자체의 형식과 중복."""
    errors = []
    for row in rows:
        errors += id_errors(f"매핑 {row['feature']}", row["feature"])
        for test, _ in row["tests"]:
            errors += [e for e in id_errors(f"매핑 {row['feature']}", row["feature"], test) if "기능 ID 형식" not in e]
    for kind, ids in (("기능", [row["feature"] for row in rows]), ("테스트", [t for row in rows for t, _ in row["tests"]])):
        errors += [f"매핑: {kind} ID가 {n}번 나온다 — {id_}" for id_, n in Counter(ids).items() if n > 1]
    return errors


def missing_errors(rows, tests):
    """매핑에 적은 테스트가 실제로 있는지."""
    names = {name for name, _ in tests}
    return [f"매핑 {test}: 테스트 {name}이(가) 없다" for row in rows for test, name in row["tests"] if name not in names]


def comment_errors(rows, tests):
    """테스트 바로 위 주석과 매핑이 서로 맞는지."""
    by_feature = {row["feature"]: row for row in rows}
    mapped = {test: name for row in rows for test, name in row["tests"]}
    errors, seen = [], []
    for name, comment in tests:
        match = COMMENT.fullmatch(comment)
        if not match:
            errors.append(f"{name}: 바로 위 주석에 「# 기능: 이름 (번호) · 기능 ID · 테스트 ID」가 없다")
            continue
        feature, test = match["feature"], match["test"]
        seen.append(test)
        errors += id_errors(name, feature, test)
        row = by_feature.get(feature)
        if row is None:
            errors.append(f"{name}: 주석의 기능 ID가 매핑에 없다 — {feature}")
        else:
            if match["name"] != row["name"]:
                errors.append(f"{name}: 주석의 기능 이름이 매핑과 다르다 — 「{match['name']}」 / 「{row['name']}」")
            if match["number"] and match["number"] != row["number"]:
                errors.append(f"{name}: 주석의 번호가 매핑과 다르다 — {match['number']} / {row['number']}")
        if test not in mapped:
            errors.append(f"{name}: 주석의 테스트 ID가 매핑에 없다 — {test}")
        elif mapped[test] != name:
            errors.append(f"{name}: 매핑에서 {test}는 {mapped[test]}이다")
    errors += [f"주석: 테스트 ID가 {n}번 나온다 — {id_}" for id_, n in Counter(seen).items() if n > 1]
    names = {name for name, _ in tests}
    errors += [f"매핑 {test}: {name}의 주석에 이 ID가 없다" for test, name in mapped.items() if name in names and test not in seen]
    return errors


def find_errors(map_text, sources, problem):
    """문제 하나의 오류 목록. 매핑의 형식 · 중복은 전체를 보고, 테스트는 문제 1(이름만)과 이 문제만 본다.

    sources: {문제 번호: [테스트 파일의 글]}
    """
    rows, errors = parse_map(map_text)
    errors += map_errors(rows)
    for number in sorted({NAMES_ONLY, problem}):
        own = [row for row in rows if row["problem"] == number]
        tests = [test for source in sources.get(number, []) for test in parse_tests(source)]
        errors += missing_errors(own, tests)
        if number != NAMES_ONLY:
            errors += comment_errors(own, tests)
    return errors


def read_files(problem):
    """(매핑 글, {문제 번호: [테스트 파일의 글]}) — ID 검사 테스트 자신(test_N_ids.py)은 뺀다."""
    sources = {
        number: [
            file.read_text(encoding="utf-8")
            for app in ("catalog", "reservations")
            for file in sorted((APP / app / "tests").glob(f"test_{number}_*.py"))
            if file.name != f"test_{number}_ids.py"
        ]
        for number in {NAMES_ONLY, problem}
    }
    return (APP / "notes" / "FEATURE_MAP.md").read_text(encoding="utf-8"), sources


def check(problem):
    """실제 파일로 find_errors()를 부른다."""
    return find_errors(*read_files(problem), problem)
