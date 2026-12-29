"""Bundle the reviewed sources for Open WebUI without runtime path imports."""
from pathlib import Path

BASE = Path(__file__).resolve().parent


def bundle():
    def read(file):
        return (BASE / file).read_text(encoding="utf8")

    engine = read("air.py").split("if __name__ ==")[0]
    engine = engine.replace('Path(__file__).resolve().parents[1]', repr_path(BASE.parent))
    qr = read("build.py").split("def build():")[0].replace("from air import DATA, catalog, unpack, PREFIX, search", "")
    core = read("tone.py")
    core = core.split("# BEGIN LOCAL IMPORTS")[0] + core.split("# END LOCAL IMPORTS")[1]
    wrapper = read("webui.py")
    return (wrapper.split("# BEGIN TOOL IMPORT")[0] + engine + qr + core +
            wrapper.split("# END TOOL IMPORT")[1])


def repr_path(path):
    return f"Path({str(path)!r})"
