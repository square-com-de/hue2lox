"""Runtime configuration from environment variables, read in one place.

Values are read on every call (not cached) so tests and the installer can
change the environment of a running process. Feature flags are enabled only
by the exact value '1'.
"""

import os
from pathlib import Path


def _flag(name, default='0'):
    return os.environ.get(name, default) == '1'


def writes_enabled():
    """Loxone may switch lights and scenes (HUE_WRITES_ENABLED)."""
    return _flag('HUE_WRITES_ENABLED')


def color_enabled():
    """RGB commands are accepted (HUE_COLOR_ENABLED)."""
    return _flag('HUE_COLOR_ENABLED')


def white_enabled():
    """White/colour-temperature commands are accepted (HUE_WHITE_ENABLED)."""
    return _flag('HUE_WHITE_ENABLED')


def legacy_enabled():
    """The historical single-lamp /hue-go/* endpoints exist (HUE_LEGACY_ENABLED, default on)."""
    return _flag('HUE_LEGACY_ENABLED', '1')


def control_token_file():
    return Path(os.environ.get('HUE_CONTROL_TOKEN_FILE', '/run/secrets/control_token'))


def admin_auth_file():
    return Path(os.environ.get('HUE_ADMIN_AUTH_FILE', '/data/admin_auth.json'))


def state_dir():
    return Path(os.environ.get('HUE_STATE_DIR', '/data'))


def hue_ca_file():
    return os.environ.get('HUE_CA_FILE', '/app/trust/huebridge-ca.pem')
