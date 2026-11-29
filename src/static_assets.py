"""Static web assets served by the admin UI: path -> file and content type."""

import io
from pathlib import Path
import zipfile
import release_version

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / 'web'
CATALOG = ROOT / 'catalog'

TEXT = 'text/plain; charset=utf-8'
HTML = 'text/html; charset=utf-8'
CSS = 'text/css; charset=utf-8'
JS = 'text/javascript; charset=utf-8'
PNG = 'image/png'

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; "
    "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
)

# Paths are relative to web/.
ASSETS = {
    '/': ('index.html', HTML),
    '/tutorial': ('tutorial.html', HTML),
    '/tutorial/en': ('tutorial-en.html', HTML),
    '/licenses': ('licenses.html', HTML),
    '/assets/app.css': ('app.css', CSS),
    '/assets/tutorial.css': ('tutorial.css', CSS),
    '/assets/i18n.js': ('i18n.js', JS),
    '/assets/locales/de.js': ('locales/de.js', JS),
    '/assets/locales/en.js': ('locales/en.js', JS),
    '/assets/lamp-icons.js': ('lamp-icons.js', JS),
    '/assets/admin.js': ('admin.js', JS),
    '/assets/bridges.js': ('bridges.js', JS),
    '/assets/scenes.js': ('scenes.js', JS),
    '/assets/discovery.js': ('discovery.js', JS),
    '/assets/discovery-help.js': ('discovery-help.js', JS),
    '/assets/monitor.js': ('monitor.js', JS),
    '/assets/app.js': ('app.js', JS),
    '/assets/sidebar-icons.svg': ('sidebar-icons.svg', 'image/svg+xml'),
    '/assets/sidebar-icons-license.txt': ('sidebar-icons-LICENSE.txt', TEXT),
    '/assets/hue2lox-logo.png': ('hue2lox-logo.png', PNG),
    '/assets/octopus.png': ('octopus.png', PNG),
    '/assets/tutorial-config.png': ('tutorial-config.png', PNG),
    '/assets/tutorial-commands.png': ('tutorial-commands.png', PNG),
    '/assets/tutorial-monitor.png': ('tutorial-monitor.png', PNG),
    '/assets/project-license.txt': ('../LICENSE', TEXT),
    '/assets/project-notice.txt': ('../NOTICE', TEXT),
    '/assets/third-party-notices.txt': ('../THIRD-PARTY-NOTICES.md', TEXT),
    '/assets/catalog-license.txt': ('../catalog/LICENSE-zigbee-herdsman-converters', TEXT),
    '/assets/hue-models.zip': (None, 'application/zip'),
}

# The model table moved into a ZIP that carries its license.
REDIRECTS = {'/assets/hue-models.csv': '/assets/hue-models.zip'}


def model_catalog_zip():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for source, target in [
            ('hue-models.csv', 'Hue-Modelltabelle.csv'),
            ('LICENSE-zigbee-herdsman-converters', 'LICENSE.txt'),
            ('README.md', 'SOURCE.md'),
        ]:
            archive.writestr(target, (CATALOG / source).read_bytes())
    return buffer.getvalue()


def load(path):
    """Return (body, content_type, extra_headers) for a known asset path, else None."""
    if path not in ASSETS:
        return None
    filename, content_type = ASSETS[path]
    headers = {}
    if path == '/assets/hue-models.zip':
        body = model_catalog_zip()
        headers['Content-Disposition'] = 'attachment; filename="Hue-Modelltabelle.zip"'
    else:
        body = (WEB / filename).read_bytes()
    if path == '/':
        version = release_version.installed_version() or 'Version unbekannt'
        body = body.replace(b'__HUE2LOX_RELEASE__', version.encode('utf-8'))
    return body, content_type, headers
