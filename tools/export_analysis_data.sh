#!/usr/bin/env bash
# Export Preach's canonical and analysis tables for the analysis project.
set -euo pipefail
REPO=$(git rev-parse --show-toplevel)
cd "$REPO"
LEAGUE=leagues/preach/league.yaml
python -m engine.cli pull "$LEAGUE"
python -m engine.cli normalize "$LEAGUE"
python -m engine.cli analyze "$LEAGUE"
OUT=$(mktemp -d)
python - "$OUT" <<'PY'
import sys, json, pathlib, datetime
import pandas as pd
out = pathlib.Path(sys.argv[1])
tables = {}
for kind in ("canonical", "analysis"):
    src = pathlib.Path(".cache") / kind / "espn" / "9954376"
    dst = out / kind
    dst.mkdir(parents=True)
    for p in sorted(src.glob("*.parquet")):
        d = pd.read_parquet(p)
        d.to_csv(dst / (p.stem + ".csv.gz"), index=False)
        tables[f"{kind}/{p.stem}"] = {"rows": len(d), "columns": {c: str(t) for c, t in d.dtypes.items()}}
meta = {"exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "league": "Preach (ESPN 9954376)", "tables": tables}
(out / "manifest.json").write_text(json.dumps(meta, indent=1))
lines = ["# Preach analysis data", "", f"Exported {meta['exported_at']}.", "",
         "Load any table with pandas.read_csv('<kind>/<table>.csv.gz'). Column types are in manifest.json.", "",
         "| table | rows | columns |", "| --- | --- | --- |"]
for name, t in tables.items():
    lines.append(f"| {name} | {t['rows']} | {', '.join(t['columns'])} |")
(out / "README.md").write_text("\n".join(lines) + "\n")
print(f"{len(tables)} tables exported")
PY
cp "$LEAGUE" "$OUT/league.yaml"
cp docs/METRICS_REFERENCE.md "$OUT/"
cp -r leagues/preach/editorial "$OUT/editorial"
URL=$(git remote get-url origin)
( cd "$OUT" && git init -q -b analysis-data && git add -A \
  && git commit -qm "Preach data export $(date +%F)" && git push -qf "$URL" analysis-data )
( cd "$OUT" && rm -rf .git && zip -qr "$REPO/preach_data.zip" . )
rm -rf "$OUT"
echo "Pushed branch analysis-data; fallback zip at preach_data.zip"
