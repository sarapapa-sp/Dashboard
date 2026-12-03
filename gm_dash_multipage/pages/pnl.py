"""Page 1: original PNL dashboard with 4 value columns."""
import dash
from core.grid_page import grid_page
from report_config import PNL

dash.register_page(__name__, path=PNL.path, name=PNL.name, nav_icon="pnl-report", order=0)
layout = grid_page(PNL)
