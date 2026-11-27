"""Bundle Traffic Label and its CVAT API into a Worker module."""
import json
from pathlib import Path

folder = Path(__file__).resolve().parent
assets = {}
for route, filename, mime in [("/", "index.html", "text/html; charset=utf-8"),
                              ("/static/style.css", "style.css", "text/css"),
                              ("/static/app.js", "app.js", "text/javascript")]:
    body = (folder / "assets" / filename).read_text(encoding="utf-8")
    assets[route] = {"body":body,"type":mime}
profile = json.loads((folder / "profile.json").read_text(encoding="utf-8"))
guideline = (folder / "guideline.md").read_text(encoding="utf-8")
output = folder / "dist/server"
output.mkdir(parents=True, exist_ok=True)
code = "const ASSETS=" + json.dumps(assets) + ";\nconst PROFILE=" + json.dumps(profile) + ";\nconst GUIDELINE=" + json.dumps(guideline) + ";\n"
code += (folder / "api.js").read_text(encoding="utf-8")
(output / "index.js").write_text(code,encoding="utf-8")
(folder / "dist/.openai").mkdir(exist_ok=True)
(folder / "dist/.openai/hosting.json").write_bytes((folder / ".openai/hosting.json").read_bytes())
print("Worker built")
