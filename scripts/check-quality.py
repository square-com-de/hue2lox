"""Offline syntax, generated translation and documentation checks (no devices)."""

import ast
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
# Pinned formatter versions; CI installs exactly these (see .github/workflows/quality.yml).
RUFF_VERSION = '0.17.6'
PRETTIER_VERSION = '3.10.1'
assert (ROOT / 'Dockerfile').read_bytes() == (ROOT / 'docker/Dockerfile.status').read_bytes(), (
    'Docker recipes diverged: update both together'
)
for path in (
    sorted((ROOT / 'src').glob('*.py'))
    + sorted((ROOT / 'tests').rglob('*.py'))
    + sorted((ROOT / 'scripts').glob('*.py'))
    + sorted((ROOT / 'tools').glob('*.py'))
    + sorted((ROOT / 'deployment').rglob('*.py'))
):
    ast.parse(path.read_text(), filename=str(path))
for path in sorted((ROOT / 'web').rglob('*.js')):
    subprocess.run(['node', '--check', str(path)], check=True, stdout=subprocess.DEVNULL)
for path in (
    sorted(ROOT.glob('*.sh')) + sorted((ROOT / 'scripts').glob('*.sh')) + sorted((ROOT / 'deployment').rglob('*.sh'))
):
    interpreter = 'bash' if 'bash' in path.read_text().splitlines()[0] else 'sh'
    subprocess.run([interpreter, '-n', str(path)], check=True)
de = json.loads((ROOT / 'web/locales/de.json').read_text())
en = json.loads((ROOT / 'web/locales/en.json').read_text())
assert de.keys() == en.keys(), 'Translation keys differ'
for name in [p.relative_to(ROOT).as_posix() for p in ROOT.glob('*.md')] + [
    p.relative_to(ROOT).as_posix() for p in (ROOT / 'docs').rglob('*.md')
]:
    path = ROOT / name
    for target in re.findall(r'\]\(([^\s)]+)', path.read_text()) + re.findall(
        r'(?:href|src)="([^"]+)"', path.read_text()
    ):
        if ':' in target or target.startswith('#'):
            continue
        assert (path.parent / target.split('#')[0]).exists(), f'{name}: missing {target}'
for name in ('README.de.md', 'README.md'):
    assert 'src="web/hue2lox-logo.png"' in (ROOT / name).read_text()
assert (ROOT / 'web/hue2lox-logo.png').is_file()


def run_tool(name, command, hint):
    try:
        subprocess.run(command, cwd=ROOT, check=True)
    except FileNotFoundError:
        raise SystemExit(f'{name} is not installed: {hint}') from None
    except subprocess.CalledProcessError:
        raise SystemExit(f'{name} check failed: {hint}') from None


ruff_hint = (
    f'python3 -m pip install ruff=={RUFF_VERSION}, then python3 -m ruff format . && python3 -m ruff check --fix .'
)
version = subprocess.run([sys.executable, '-m', 'ruff', '--version'], capture_output=True, text=True).stdout.split()
if version[-1:] != [RUFF_VERSION]:
    raise SystemExit(f'ruff {RUFF_VERSION} is required: {ruff_hint}')
run_tool('ruff format', [sys.executable, '-m', 'ruff', 'format', '--check', '.'], ruff_hint)
run_tool('ruff', [sys.executable, '-m', 'ruff', 'check', '.'], ruff_hint)
run_tool(
    'prettier',
    ['npx', '--yes', f'prettier@{PRETTIER_VERSION}', '--check', 'web/*.js'],
    f"npx --yes prettier@{PRETTIER_VERSION} --write 'web/*.js'",
)
print(
    'PASS: Python, JavaScript and shell syntax, ruff/prettier formatting, translation keys, documentation links and README logo.'
)
