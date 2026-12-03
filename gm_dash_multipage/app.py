"""Global Markets Dash app with an extendable left-hand page navigator.

Start from the project root: python app.py
"""
from pathlib import Path
import plotly
import logging
import os

import dash
from dash import Dash, Input, Output, dcc, html

from flask import abort, redirect, send_from_directory
from report_config import ROOT
from core.user_service import get_current_user

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')

app = Dash(
    __name__, use_pages=True, pages_folder='pages',
    suppress_callback_exceptions=True,
    external_scripts=['/vendor/plotly.min.js'],
    title='Global Markets | PNL Reporting',
)
server = app.server


@server.get("/vendor/plotly.min.js")
def plotly_bundle():
    return send_from_directory(Path(plotly.__file__).parent / "package_data", "plotly.min.js")


@server.get("/guide", strict_slashes=False)
def add_page_guide():
    return redirect("/guide/add_a_page.html")


@server.get("/guide/<name>")
def guide_document(name):
    if name not in {"Dashboard_From_Scratch.html", "architecture.html", "add_a_graph.html", "add_a_page.html"}:
        abort(404)
    return send_from_directory(ROOT / "guide", name)


def navigation_links(pathname: str | None):
    """Generate active links from Dash's page registry; no hard-coded pages."""
    pathname = (pathname or '/').rstrip('/') or '/'
    pages = sorted(dash.page_registry.values(), key=lambda page: (page.get('order') is None, page.get('order'), page['name']))
    return [
        dcc.Link([
            html.Img(src=dash.get_asset_url(f"icons/{page.get('nav_icon', 'analytics')}.png"),
                     alt='', className='page-icon'),
            html.Span(page['name'], className='nav-text'),
        ], href=page['relative_path'],
           className=('sidebar-link active' if pathname == (page['relative_path'].rstrip('/') or '/')
                      else 'sidebar-link'),
           title=page['name'])
        for page in pages
    ]


def serve_layout():
    user_id, username = get_current_user()
    return html.Div([
        dcc.Location(id='page-url', refresh=False),
        html.Aside([
            html.Div([
                html.Div('GM', className='brand-mark'),
                html.Div([
                    html.Div('GLOBAL MARKETS', className='eyebrow sidebar-eyebrow'),
                    html.Div('PNL Reporting', className='brand-title'),
                ], className='brand-copy'),
            ], className='brand'),
            html.Div('WORKSPACE', className='sidebar-heading'),
            html.Nav(id='sidebar-navigation',
                     children=navigation_links('/'),
                     className='navigation',
                     **{'aria-label': 'Dashboard pages'}),
            html.Div([
                html.Div([
                    html.Span((username.strip() or user_id or '?')[0].upper(),
                              className='sidebar-avatar', **{'aria-hidden': 'true'}),
                    html.Div([html.Strong(username), html.Span(f'User ID: {user_id}')],
                             className='sidebar-user-details'),
                ], className='sidebar-identity'),
                html.Span('REPORTING PLATFORM', className='sidebar-foot-title'),
                html.Span('Global Markets Analytics', className='sidebar-foot-subtitle'),
            ], className='sidebar-footer'),
        ], className='sidebar'),
        html.Div([
            html.Header([
                html.Div('Global Markets / Analytics', className='topbar-context'),

            ], className='topbar'),
            dash.page_container,

        ], className='main-area'),
    ], className='app-shell')


app.layout = serve_layout


@app.callback(Output('sidebar-navigation', 'children'), Input('page-url', 'pathname'))
def update_navigation(pathname):
    return navigation_links(pathname)


def main():
    app.run(host=os.environ.get('DASH_HOST', '127.0.0.1'),
            port=int(os.environ.get('DASH_PORT', '8050')),
            debug=os.environ.get('DASH_DEBUG', '0') == '1')


if __name__ == '__main__':
    main()
