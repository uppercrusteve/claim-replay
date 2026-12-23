#!/usr/bin/env python
"""claim-replay — 报告里每条结论都得挂一条能重放的命令，审计器逐条真跑。

上游审计 skill 的硬要求是「每步产出可机器复核，不只交散文」。这块把它做成对任意 Markdown
报告的外挂检查：结论用固定标记写，证据行必须带命令和声明退出码，审计时全部重放一遍，
声明和实际对不上就报。

    python claim_replay.py audit report.md          # 真跑，退出码 0/1/2
    python claim_replay.py audit report.md --no-run # 只查格式，不执行
"""

import argparse
import json
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ALLOW = {"python", "python3", "bash", "sh", "node", "git", "ls", "cat"}
CLAIM_RX = re.compile(r"^\s*-\s*\[claim\s+([A-Za-z][\w.-]*)\]\s*(.*)$")
EVID_RX = re.compile(r"^\s{2,}evidence:\s*(.+)$")
ART_RX = re.compile(r"^\s{2,}artifact:\s*(\S.*)$")
EXIT_RX = re.compile(r"(?:^|\s)exit=(\d+)(?=\s|$)")
CMD_RX = re.compile(r"`([^`]+)`")
EXPECT_RX = re.compile(r'(?:^|\s)expect=("(?:[^"]*)"|\S+)')
THIN = 6


class Usage(Exception):
    pass


def parse(text):
    """拆成 [{id, text, line, evidence: [...], artifacts: [...]}]，外加脱管的证据行。"""
    claims, orphans, section = [], [], None
    sections = []
    cur = None
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if line.startswith("##"):
            section = {
                "title": line.lstrip("# ").strip(),
                "line": no,
                "prose": 0,
                "claims": 0,
            }
            sections.append(section)
            cur = None
            continue
        if not line.strip():
            continue
        m = CLAIM_RX.match(line)
        if m:
            cur = {
                "id": m.group(1),
                "text": m.group(2).strip(),
                "line": no,
                "evidence": [],
                "artifacts": [],
            }
            claims.append(cur)
            if section:
                section["claims"] += 1
            continue
        if EVID_RX.match(line) or ART_RX.match(line):
            kind = "evidence" if EVID_RX.match(line) else "artifacts"
            body = (EVID_RX.match(line) or ART_RX.match(line)).group(1).strip()
            if cur is None:
                orphans.append({"line": no, "kind": kind, "body": body})
            elif kind == "evidence":
                cur["evidence"].append({"line": no, "body": body})
            else:
                cur["artifacts"].append({"line": no, "body": body})
            continue
        if section:
            section["prose"] += 1
    return claims, orphans, sections


def parse_evidence(body):
    """把一条 evidence 行拆成 (command, declared_exit, expect)。坏行返回 None。"""
    cmd = CMD_RX.search(body)
    if not cmd:
        return None
    # 按 span 切掉命令本身，别用 str.replace：命令叫 x 时会把 exit 里的 x 一起换掉
    rest = body[: cmd.start()] + " " + body[cmd.end() :]
    ex = EXIT_RX.search(rest)
    if not ex:
        return None
    expect = EXPECT_RX.search(rest)
    val = expect.group(1) if expect else None
    if val and val.startswith('"') and val.endswith('"') and len(val) >= 2:
        val = val[1:-1]
    return cmd.group(1).strip(), int(ex.group(1)), val


def audit(report, run=True, timeout=20, allow=None, cwd=None):
    allow = set(allow or ALLOW)
    base = cwd or os.path.dirname(os.path.abspath(report))
    try:
        with open(report, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as e:
        raise Usage(str(e))

    claims, orphans, sections = parse(text)
    findings = []

    def add(code, where, detail):
        findings.append({"code": code, "where": where, "detail": detail})

    ids = {}
    for c in claims:
        ids[c["id"]] = ids.get(c["id"], 0) + 1
        if len(c["text"]) < THIN:
            add(
                "C106",
                f"claim {c['id']} @{c['line']}",
                f"结论太短({len(c['text'])}字符)",
            )
    for cid, n in ids.items():
        if n > 1:
            add("C109", f"claim {cid}", f"id 重复 {n} 次")
        if not re.fullmatch(r"[A-Za-z][\w.-]*", cid):
            add("C109", f"claim {cid}", "id 只能由字母开头")

    for o in orphans:
        add("C111", f"@{o['line']}", f"{o['kind']} 行没有归属的 claim")

    for c in claims:
        if not c["evidence"]:
            add(
                "C103",
                f"claim {c['id']} @{c['line']}",
                "没有 evidence 行，结论没人认领",
            )

    for s in sections:
        if s["claims"] == 0 and s["prose"] >= 3:
            add(
                "C105",
                f"##{s['title']} @{s['line']}",
                f"{s['prose']} 行散文，0 条 claim",
            )

    total = backed = 0
    for c in claims:
        ok_all = bool(c["evidence"])
        for a in c["artifacts"]:
            if not os.path.exists(os.path.join(base, a["body"])):
                add("C104", f"claim {c['id']} @{a['line']}", f"产物不存在: {a['body']}")
                ok_all = False
        for ev in c["evidence"]:
            total += 1
            parsed = parse_evidence(ev["body"])
            if not parsed:
                add(
                    "C110",
                    f"claim {c['id']} @{ev['line']}",
                    "evidence 行缺反引号命令或 exit=N",
                )
                ok_all = False
                continue
            cmd, declared, expect = parsed
            head = cmd.split()[0]
            if head not in allow:
                add("C108", f"claim {c['id']} @{ev['line']}", f"命令 {head} 不在白名单")
                ok_all = False
                continue
            if not run:
                continue
            try:
                r = subprocess.run(
                    cmd,
                    shell=True,
                    cwd=base,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                )
            except subprocess.TimeoutExpired:
                add("C107", f"claim {c['id']} @{ev['line']}", f"超时 {timeout}s: {cmd}")
                ok_all = False
                continue
            out = (r.stdout or "") + (r.stderr or "")
            if r.returncode != declared:
                add(
                    "C101",
                    f"claim {c['id']} @{ev['line']}",
                    f"声明 exit={declared}，实际 exit={r.returncode}: {cmd}",
                )
                ok_all = False
            if expect is not None and expect not in out:
                add("C102", f"claim {c['id']} @{ev['line']}", f"输出里没有 {expect!r}")
                ok_all = False
        if ok_all:
            backed += 1

    coverage = round(backed / len(claims), 3) if claims else 0.0
    return {
        "report": report,
        "claims": len(claims),
        "evidence": total,
        "backed": backed,
        "coverage": coverage,
        "ran": run,
        "verdict": "pass" if not findings else "fail",
        "findings": findings,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="claim_replay")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit", help="审一份报告")
    a.add_argument("report")
    a.add_argument("--no-run", action="store_true", help="只查格式，不执行命令")
    a.add_argument("--timeout", type=float, default=20)
    a.add_argument("--allow", default="", help="追加白名单，逗号分隔")
    a.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    allow = set(filter(None, (x.strip() for x in args.allow.split(","))))
    try:
        res = audit(args.report, run=not args.no_run, timeout=args.timeout, allow=allow)
    except Usage as e:
        print(f"错误: {e}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        for f in res["findings"]:
            print(f"{f['code']} {f['where']}: {f['detail']}")
        print(
            f"{res['verdict']} claim={res['claims']} evidence={res['evidence']} "
            f"backed={res['backed']} coverage={res['coverage']}"
            + ("" if res["ran"] else " (未执行)")
        )
    return 0 if res["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
