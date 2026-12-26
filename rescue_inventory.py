#!/usr/bin/env python3
"""Phase-5 rescue step 1: freeze and inventory the pre-gate corpus.

Extracts output/categories/*.md from commit eb8612e via `git archive`,
SHA-256 hashes every file, then parses every table row with the stable
rule (strip outer pipes -> 9 fields). Nothing is judged here: this step
only accounts for every input row so later decisions can prove that
100% of rows received a disposition. Malformed rows are counted and
sampled, never silently dropped. Output: output/phase5/inventory.json
(deterministic, sorted keys).
"""
import collections
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile

BASE_COMMIT = "eb8612e"
URL_RE = re.compile(r"\((https?://[^)]+)\)")


def extract(dest: pathlib.Path) -> None:
    proc = subprocess.run(
        ["git", "archive", BASE_COMMIT, "output/categories"],
        capture_output=True, check=True)
    with subprocess.Popen(["tar", "-x", "-C", str(dest)],
                          stdin=subprocess.PIPE) as tar:
        tar.communicate(proc.stdout)


def parse_file(path: pathlib.Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    valid, malformed = 0, 0
    examples = []
    urls = []
    srcs, accesses = collections.Counter(), collections.Counter()
    empty_authors = empty_year = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.startswith("|") or "LINK" not in line:
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        m = URL_RE.search(parts[-1]) if parts else None
        if len(parts) != 9 or not m:
            malformed += 1
            if len(examples) < 3:
                examples.append({"line": lineno, "fields": len(parts),
                                 "text": line.strip()[:200]})
            continue
        valid += 1
        urls.append(m.group(1))
        srcs[parts[6]] += 1
        accesses[parts[7]] += 1
        if not parts[1] or parts[1] == "-":
            empty_authors += 1
        if not parts[3] or parts[3] == "-":
            empty_year += 1
    return {
        "file": path.name, "sha256": sha, "bytes": path.stat().st_size,
        "valid_rows": valid, "malformed_rows": malformed,
        "malformed_examples": examples,
        "unique_urls_in_file": len(set(urls)),
        "empty_or_dash_authors": empty_authors,
        "empty_or_dash_pages_field": empty_year,
        "src_values_top": srcs.most_common(8),
        "access_values": dict(accesses.most_common()),
    }, urls


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        dest = pathlib.Path(td)
        extract(dest)
        catdir = dest / "output" / "categories"
        files = sorted(catdir.glob("*.md"))
        if not files:
            print("ERROR: no category files extracted", file=sys.stderr)
            return 1
        per_file, all_urls = [], collections.Counter()
        for f in files:
            info, urls = parse_file(f)
            per_file.append(info)
            all_urls.update(urls)
        occ = collections.Counter(all_urls.values())
        src_all = collections.Counter()
        for info in per_file:
            src_all.update(dict(info["src_values_top"]))
        inventory = {
            "base_commit": BASE_COMMIT,
            "files": per_file,
            "totals": {
                "files": len(files),
                "valid_rows": sum(i["valid_rows"] for i in per_file),
                "malformed_rows": sum(i["malformed_rows"] for i in per_file),
                "unique_urls": len(all_urls),
                "url_occurrence_histogram": {
                    str(k): occ[k] for k in sorted(occ)},
                "total_bytes": sum(i["bytes"] for i in per_file),
                "src_short_suspects_top":
                    [(s, c) for s, c in src_all.most_common(40)
                     if len(s) <= 4][:10],
            },
        }
    out = pathlib.Path("output/phase5/inventory.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(inventory, ensure_ascii=False, indent=2,
                              sort_keys=True) + "\n", encoding="utf-8")
    t = inventory["totals"]
    print(f"files={t['files']} valid_rows={t['valid_rows']} "
          f"malformed={t['malformed_rows']} unique_urls={t['unique_urls']} "
          f"bytes={t['total_bytes']}")
    print("occurrence histogram (occurrences per url -> #urls):",
          t["url_occurrence_histogram"])
    print("short src suspects:", t["src_short_suspects_top"])
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
