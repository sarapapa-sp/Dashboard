"""Page 2: separate source file; 9 Daily/MTD/YTD values across V0/V1/V3."""
import dash
from core.grid_page import grid_page
from report_config import VERSIONS

dash.register_page(__name__, path=VERSIONS.path, name=VERSIONS.name, nav_icon="versions", order=1)
layout = grid_page(VERSIONS)
