#!/usr/bin/env python3
"""openvps-cron-lint: check a crontab before it reaches the server.

Catches the mistakes that make a job silently never run: the wrong number of
fields, a value outside its range, a reversed range, a zero step, an unknown
month or day name, an @shortcut that does not exist. Also flags duplicate jobs
and a job scheduled every single minute. Exit code 1 on a high finding.
"""

import argparse
import json
import re
import sys

HIGH = "high"
MEDIUM = "medium"
LOW = "low"

FIELDS = [
    ("minute", 0, 59, (), 0),
    ("hour", 0, 23, (), 0),
    ("day of month", 1, 31, (), 0),
    ("month", 1, 12, ("jan", "feb", "mar", "apr", "may", "jun",
                      "jul", "aug", "sep", "oct", "nov", "dec"), 1),
    ("day of week", 0, 7, ("sun", "mon", "tue", "wed", "thu", "fri", "sat"), 0),
]

SHORTCUTS = {
    "@reboot", "@yearly", "@annually", "@monthly", "@weekly", "@daily",
    "@midnight", "@hourly",
}

ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\s*=")
NUMBER_OR_NAME = re.compile(r"^[A-Za-z0-9]+$")


def check_field(text, index):
    """Return a list of problems for one cron field."""
    name, low, high, names, base = FIELDS[index]
    problems = []
    for part in text.split(","):
        if not part:
            problems.append("%s field has an empty list item" % name)
            continue
        step = None
        if "/" in part:
            base, _, step_text = part.partition("/")
            if not step_text.isdigit():
                problems.append("%s step %r is not a number" % (name, step_text))
                continue
            step = int(step_text)
            if step == 0:
                problems.append("%s step is 0, which matches nothing" % name)
                continue
            part = base
        if part == "*":
            continue
        if "-" in part:
            start, _, end = part.partition("-")
            values = [resolve(start, names, base), resolve(end, names, base)]
            if None in values:
                problems.append("%s range %r has a name that is not allowed" % (name, part))
                continue
            if values[0] > values[1]:
                problems.append("%s range %r is reversed" % (name, part))
                continue
            if values[0] < low or values[1] > high:
                problems.append("%s range %r is outside %d-%d" % (name, part, low, high))
            continue
        value = resolve(part, names, base)
        if value is None:
            problems.append("%s value %r is not a number or a known name" % (name, part))
            continue
        if value < low or value > high:
            problems.append("%s value %d is outside %d-%d" % (name, value, low, high))
    return problems


def resolve(token, names, base=0):
    text = token.strip().lower()
    if text.isdigit():
        return int(text)
    if text in names:
        return names.index(text) + base
    return None


def lint(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            lines = handle.readlines()
    except OSError as exc:
        sys.stderr.write("openvps-cron-lint: cannot read %s: %s\n" % (path, exc.strerror))
        raise SystemExit(2)

    findings = []
    jobs = []
    seen = {}

    def add(kind, severity, line, detail):
        findings.append({"kind": kind, "severity": severity, "line": line, "detail": detail})

    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ENV_ASSIGN.match(line) and not line.startswith("@"):
            continue
        if line.startswith("@"):
            shortcut = line.split()[0]
            if shortcut not in SHORTCUTS:
                add("unknown-shortcut", HIGH, number,
                    "%s is not a cron shortcut" % shortcut)
            elif len(line.split()) < 2:
                add("shortcut-without-command", HIGH, number,
                    "%s has no command" % shortcut)
            jobs.append((number, shortcut, line))
            continue
        parts = line.split(None, 5)
        if len(parts) < 6:
            if len(parts) == 5:
                add("too-few-fields", HIGH, number,
                    "no command after the 5 time fields")
            else:
                add("too-few-fields", HIGH, number,
                    "expected 5 time fields and a command, found %d field%s"
                    % (len(parts), "" if len(parts) == 1 else "s"))
            continue
        schedule = parts[:5]
        command = parts[5].strip()
        if not command:
            add("empty-command", HIGH, number, "the schedule has no command")
        problems = []
        for index, field in enumerate(schedule):
            problems.extend(check_field(field, index))
        for problem in problems:
            add("bad-field", HIGH, number, problem)
        key = " ".join(schedule) + " " + command
        if key in seen:
            add("duplicate-job", LOW, number,
                "same schedule and command as line %d" % seen[key])
        else:
            seen[key] = number
        if schedule[:5] == ["*", "*", "*", "*", "*"]:
            add("every-minute", MEDIUM, number, "this job runs every single minute")
        jobs.append((number, " ".join(schedule), command))

    order = {HIGH: 0, MEDIUM: 1, LOW: 2}
    findings.sort(key=lambda item: (order[item["severity"]], item["line"]))
    return {
        "path": path,
        "jobs": len(jobs),
        "findings": findings,
        "high": len([item for item in findings if item["severity"] == HIGH]),
        "medium": len([item for item in findings if item["severity"] == MEDIUM]),
        "low": len([item for item in findings if item["severity"] == LOW]),
    }


def render_text(results):
    out = ["openvps-cron-lint"]
    high = medium = low = 0
    for result in results:
        out.append("")
        out.append("%s (%d job%s)" % (result["path"], result["jobs"],
                                      "" if result["jobs"] == 1 else "s"))
        if not result["findings"]:
            out.append("  OK")
            continue
        for item in result["findings"]:
            out.append("  line %-4d %-6s %-22s %s"
                       % (item["line"], item["severity"].upper(), item["kind"], item["detail"]))
        high += result["high"]
        medium += result["medium"]
        low += result["low"]
    out.append("")
    out.append("summary: %d high, %d medium, %d low" % (high, medium, low))
    if high:
        out.append("FAILED: %d high finding%s" % (high, "" if high == 1 else "s"))
    else:
        out.append("OK: no high findings")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="openvps-cron-lint",
        description="Check crontab files for mistakes.",
    )
    parser.add_argument("files", nargs="+", help="crontab files to check")
    parser.add_argument("--fail-on", choices=("high", "any", "none"), default="high",
                        help="which findings fail the run (default: high)")
    parser.add_argument("--json", action="store_true", help="JSON output")
    opts = parser.parse_args(argv)

    results = [lint(path) for path in opts.files]
    high = sum(result["high"] for result in results)
    any_finding = any(result["findings"] for result in results)

    if opts.json:
        print(json.dumps({"fail_on": opts.fail_on, "high": high, "files": results}, indent=2))
    else:
        print(render_text(results))

    if opts.fail_on == "none":
        return 0
    if opts.fail_on == "any":
        return 1 if any_finding else 0
    return 1 if high else 0


if __name__ == "__main__":
    sys.exit(main())
