"""One-call wiring for report pages. Ordinary Dash pages do not use this module."""
from pathlib import Path
import os

import dash
import pandas as pd

from core.data_service import canonical_field
from core.report_callbacks import register_report_callbacks
from core.report_page import layout as report_layout
from report_config import ROOT, ReportSpec


def grid_page(spec: ReportSpec):
    register_report_callbacks(spec)
    return report_layout(spec)


def file_grid_page(module: str, source: str, *, measures, filters=("cobdate",),
                   row_groups=("cobdate",), default_values=None, subtitle=""):
    """Build a COB report from its file headers and registered Dash page metadata."""
    page = dash.page_registry[module]
    key = module.replace(".", "-")
    env = "DASH_" + key.upper().replace("-", "_") + "_FILE"
    path = Path(os.environ.get(env) or ROOT / source)
    if path.suffix.lower() == ".csv":
        columns = pd.read_csv(path, nrows=0).columns
    elif path.suffix.lower() in {".xlsx", ".xlsm"}:
        columns = pd.read_excel(path, nrows=0, engine="openpyxl").columns
    else:
        raise ValueError(f"{page['name']}: use a CSV or Excel source")
    headers = {canonical_field(col): str(col) for col in columns}
    values = tuple(canonical_field(f) for f in measures)
    filters = tuple(dict.fromkeys(("cobdate", *(canonical_field(f) for f in filters))))
    groups = tuple(canonical_field(f) for f in row_groups)
    defaults = values if default_values is None else tuple(canonical_field(f) for f in default_values)
    if len(headers) != len(columns) or not values or len(values) != len(set(values)):
        raise ValueError(f"{page['name']}: use distinct column names and at least one measure")
    dimensions = tuple(f for f in headers if f not in values and f != "cobdate")
    missing = (set(values) | set(filters) | set(groups)) - headers.keys()
    if missing or set(values).intersection((*filters, *groups)) or not set(defaults) <= set(values):
        raise ValueError(f"{page['name']}: check measures, filters and row groups against {path.name}; missing {sorted(missing)}")
    return grid_page(ReportSpec(
        key=key, name=page["name"], path=page["path"], title=page["name"],
        subtitle=subtitle, source_env=env, sample_path=source,
        dimensions=dimensions, values=tuple((f, headers[f]) for f in values),
        filters=filters, row_defaults=groups, default_values=defaults,
        optional_dimensions=(),
    ))
