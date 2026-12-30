"""Build everything: python run.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from posr import config as C, figures, pipeline  # noqa: E402
from posr.dashboard import render_dashboard  # noqa: E402
from posr.excel import build_workbook  # noqa: E402

out = pipeline.build()
figs = figures.build(out)
(C.RESULTS / "dashboard.html").write_text(render_dashboard(out, figs))
build_workbook(out, C.RESULTS / "Supplier_Review.xlsx")
print(f"{int(out['checks']['passed'].sum())} of {len(out['checks'])} data checks passed; outputs in results/")
