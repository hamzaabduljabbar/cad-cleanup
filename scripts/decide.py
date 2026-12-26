"""Step 2. Write the decisions into job/groups.csv.   py scripts/decide.py job decisions.csv

decisions.csv has one row per decision: groups,what,action,why. "groups" is one or more group numbers: "3", "1 4 9-12", "11.2".
A group named twice, a number that doesn't exist or an unknown action stops the run, and groups left without a decision are listed.
"""
import csv
import re
import sys


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    job, src = sys.argv[1:3]
    with open(f"{job}/groups.csv", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    at, got, bad = {r["n"]: r for r in rows}, {}, []
    with open(src, encoding="utf-8-sig", newline="") as fh:
        for line, d in enumerate(csv.DictReader(fh), 2):
            action, what, why = ((d.get(k) or "").strip() for k in ("action", "what", "why"))
            if action not in ("keep", "remove", "ask"):
                bad.append(f"line {line}: action '{action}' should be keep, remove or ask")
            if action == "keep" and not what:
                bad.append(f"line {line}: kept, but 'what' is empty")
            if action in ("remove", "ask") and not why:
                bad.append(f"line {line}: {action} needs a reason in 'why'")
            for t in re.split(r"[\s,;]+", (d.get("groups") or "").strip()):
                m = re.fullmatch(r"(\d+)-(\d+)", t)
                for n in [str(k) for k in range(int(m[1]), int(m[2]) + 1)] if m else [t]:
                    if n not in at:
                        bad.append(f"line {line}: there is no group '{n}'")
                    elif n in got:
                        bad.append(f"line {line}: group {n} is decided twice")
                    else:
                        got[n] = (what, action, why)
    if bad:
        raise SystemExit("Nothing was written:\n  " + "\n  ".join(bad))
    for n, (what, action, why) in got.items():
        at[n].update(what=what, action=action, why=why)
    with open(f"{job}/groups.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    left = [r["n"] for r in rows if not r["action"]]
    print(f"{len(got)} groups decided, {len(left)} left" + (f": {' '.join(left[:60])}" if left else ""))


if __name__ == "__main__":
    main()
