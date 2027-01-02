"""Embed the checked aggregate data into a standalone, offline HTML dashboard."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
source=ROOT/"dashboard-template.html"
data=ROOT/"outputs/dashboard-data.json"
target=ROOT/"fashion-returns-dashboard.html"
template=source.read_text(encoding="utf-8")
if template.count("__DATA__") != 1:
    raise ValueError("dashboard template placeholder missing or duplicated")
content=json.dumps(json.loads(data.read_text(encoding="utf-8")),
                   ensure_ascii=False,separators=(",",":")).replace("</","<\\/")
target.write_text(template.replace("__DATA__",content),encoding="utf-8")
print(target.name, target.stat().st_size, "bytes")
