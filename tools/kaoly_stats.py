"""Regenerate the local Kaoly badge and source table from this checkout."""
import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    "src/remontada": "Library and CLI",
    ".": "Match analysis and exports",
    "benchmark": "Tracking benchmark",
    "tests": "Tests",
    "tools": "Project tools",
    "paper": "Research paper",
}
START = "<!-- kaoly:begin -->"
END = "<!-- kaoly:end -->"


def inventory():
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.kao"],
        cwd=ROOT,
    ).split(b"\0")
    groups = {name: [0, 0, 0] for name in GROUPS}
    for entry in sorted(set(filter(None, names))):
        relative = Path(os.fsdecode(entry))
        key = relative.parent.as_posix()
        if key not in GROUPS or relative.name.startswith("."):
            continue
        path = ROOT / relative
        if not path.is_file() or path.is_symlink() or path.resolve() != path:
            continue
        raw = path.read_bytes()
        lines = sum(bool(line.strip()) for line in raw.decode("utf-8").splitlines())
        groups[key][0] += 1
        groups[key][1] += lines
        groups[key][2] += len(raw)
    return groups


def banner(files, lines, size):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="544" height="88" viewBox="0 0 544 88" role="img" aria-labelledby="name">
  <title id="name">Built in Kaoly · .kao · {files} files · {lines:,} nonblank lines · {size:,} bytes</title>
  <rect x="1" y="1" width="542" height="86" rx="14" fill="#101f3a" stroke="#435775" stroke-width="2"/>
  <g font-family="DejaVu Sans,Arial,sans-serif">
    <text x="21" y="39" font-size="29" font-weight="700" fill="#fcf1d9">Built in <tspan fill="#ffcc67">Kaoly</tspan> · <tspan fill="#8ce1cc" font-family="DejaVu Sans Mono,monospace">.kao</tspan></text>
    <text x="23" y="66" font-size="16" fill="#dfebf7">{files} files · {lines:,} nonblank lines · {size:,} bytes</text>
  </g>
  <g fill="none" stroke="#52758a" stroke-width="1.5">
    <rect x="431" y="14" width="92" height="60" rx="2"/>
    <path d="M477 14V74 M431 28H446V60H431 M523 28H508V60H523"/>
    <circle cx="477" cy="44" r="9"/>
  </g>
  <path d="M449 58L461 31L486 56" fill="none" stroke="#8ce1cc" stroke-width="2.5"/>
  <path d="M486 56L507 24" stroke="#ffcc67" stroke-width="2.5"/>
  <g fill="#8ce1cc"><circle cx="449" cy="58" r="4"/><circle cx="461" cy="31" r="4"/></g>
  <g fill="#ffcc67"><circle cx="486" cy="56" r="4"/><circle cx="507" cy="24" r="4.5"/></g>
</svg>
"""


def table(groups, totals):
    rows = [START, "", "| Subsystem | Files | Nonblank lines | Bytes | Relative size |",
            "| :--- | ---: | ---: | ---: | :--- |"]
    longest = max(1, max(row[1] for row in groups.values()))
    for key, (files, lines, size) in groups.items():
        bar = "█" * round(12 * lines / longest)
        rows.append(f"| [{GROUPS[key]}]({key}/) | {files} | {lines:,} | {size:,} | {bar} |")
    files, lines, size = totals
    rows.extend([f"| **Total** | **{files}** | **{lines:,}** | **{size:,}** | |", "", END])
    return "\n".join(rows)


def main():
    groups = inventory()
    totals = tuple(map(sum, zip(*groups.values())))
    guide = ROOT / "KAOLY.md"
    text = guide.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError("Expected one Kaoly source inventory in KAOLY.md")
    updated = text.split(START)[0] + table(groups, totals) + text.split(END)[1]
    (ROOT / "assets/kaoly.svg").write_text(banner(*totals), encoding="utf-8", newline="\n")
    guide.write_text(updated, encoding="utf-8", newline="\n")
    print(f"{totals[0]} Kaoly files, {totals[1]:,} nonblank lines, {totals[2]:,} bytes")


if __name__ == "__main__":
    main()
