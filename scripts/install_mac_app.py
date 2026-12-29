"""Create InsightPilot.app: a double-click icon that opens the app in the browser, with no Terminal window.

    .venv/bin/python scripts/install_mac_app.py [--folder ~/Applications] [--desktop]

The app is a small launcher for this project folder and its existing environment. It installs no packages,
downloads nothing, and can be moved to the Trash at any time; projects and data are not inside it.
"""
import argparse
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
IDENTIFIER = 'local.insightpilot.launcher'
SCRIPT = '''#!/bin/bash
# Starts InsightPilot in the background, or opens it when it is already running.
PROJECT={project}
LOG="$HOME/Library/Logs/InsightPilot.log"
fail() {{ /usr/bin/osascript -e 'on run argv' -e 'display dialog (item 1 of argv) with title "InsightPilot" buttons {{"OK"}} default button 1 with icon caution' -e 'end run' "$1" >/dev/null 2>&1; exit 1; }}
[ -d "$PROJECT" ] || fail "The project folder was not found: $PROJECT. If you moved it, run scripts/install_mac_app.py from its new place."
[ -x "$PROJECT/.venv/bin/python" ] || fail "The Python environment is missing in $PROJECT. Run once in that folder: uv sync --locked"
cd "$PROJECT" || fail "The project folder could not be opened."
mkdir -p "$HOME/Library/Logs"
/usr/bin/nohup "$PROJECT/.venv/bin/python" "$PROJECT/scripts/launch_insightpilot.py" --background >"$LOG" 2>&1 </dev/null &
LAUNCHER=$!
# A start that fails does so within seconds; a healthy one keeps running or has already opened the page.
for _ in $(seq 1 60); do
    if ! kill -0 "$LAUNCHER" 2>/dev/null; then
        wait "$LAUNCHER" && exit 0
        fail "InsightPilot could not start. $(tail -n 3 "$LOG" | cut -c1-400)"
    fi
    grep -q '^Open InsightPilot:' "$LOG" 2>/dev/null && exit 0
    sleep 0.5
done
'''


def icon(target):
    """Draw the icon and convert it with the tools that come with macOS."""
    from PIL import Image, ImageDraw
    size = 1024; image = Image.new('RGBA', (size, size)); mask = Image.new('L', (size, size)); ImageDraw.Draw(mask).rounded_rectangle((90, 90, 934, 934), 190, fill=255)
    shade = Image.new('RGBA', (size, size))
    for y in range(size):
        t = y / size; ImageDraw.Draw(shade).line((0, y, size, y), fill=(int(97 - 45 * t), int(213 - 75 * t), int(197 + 40 * t), 255))
    image.paste(shade, (0, 0), mask); draw = ImageDraw.Draw(image); ink = (6, 35, 31, 255)
    for x, top in ((300, 610), (440, 500), (580, 555), (720, 360)): draw.rounded_rectangle((x - 45, top, x + 45, 740), 20, fill=ink)
    draw.line([(300, 500), (440, 390), (580, 440), (720, 250)], fill=(255, 255, 255, 255), width=26, joint='curve')
    for x, y in ((300, 500), (440, 390), (580, 440), (720, 250)): draw.ellipse((x - 28, y - 28, x + 28, y + 28), fill=(255, 255, 255, 255))
    with tempfile.TemporaryDirectory() as folder:
        iconset = Path(folder) / 'icon.iconset'; iconset.mkdir()
        for points in (16, 32, 128, 256, 512):
            for scale in (1, 2): image.resize((points * scale,) * 2, Image.LANCZOS).save(iconset / f'icon_{points}x{points}{"@2x" if scale == 2 else ""}.png')
        subprocess.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(target)], check=True)


def quoted(text): return "'" + str(text).replace("'", "'\\''") + "'"


def owned(app):
    """True for an app this script made, so nothing else is ever replaced."""
    try: return plistlib.loads((app / 'Contents/Info.plist').read_bytes()).get('CFBundleIdentifier') == IDENTIFIER
    except (OSError, plistlib.InvalidFileException): return False


def install(folder, *, project=ROOT, draw_icon=True):
    app = Path(folder).expanduser() / 'InsightPilot.app'
    if app.exists():
        if not owned(app): raise SystemExit(f'{app} already exists and was not made by this script. Nothing was changed.')
        shutil.rmtree(app)
    (app / 'Contents/MacOS').mkdir(parents=True); (app / 'Contents/Resources').mkdir()
    script = app / 'Contents/MacOS/InsightPilot'; script.write_text(SCRIPT.format(project=quoted(project))); script.chmod(0o755)
    details = {'CFBundleName': 'InsightPilot', 'CFBundleDisplayName': 'InsightPilot', 'CFBundleIdentifier': IDENTIFIER, 'CFBundleExecutable': 'InsightPilot',
               'CFBundlePackageType': 'APPL', 'CFBundleShortVersionString': '1.0', 'CFBundleVersion': '1', 'LSUIElement': True, 'LSMinimumSystemVersion': '11.0'}
    if draw_icon: icon(app / 'Contents/Resources/icon.icns'); details['CFBundleIconFile'] = 'icon'
    (app / 'Contents/Info.plist').write_bytes(plistlib.dumps(details))
    return app


def desktop_link(app):
    link = Path.home() / 'Desktop/InsightPilot'
    if link.is_symlink() and link.resolve().name == 'InsightPilot.app': link.unlink()
    if link.exists() or link.is_symlink(): print(f'{link} already exists, so no Desktop shortcut was made.'); return None
    link.symlink_to(app); return link


def main():
    if sys.platform != 'darwin': raise SystemExit('This makes a macOS app. On other systems, use the web edition or: uv run streamlit run app.py')
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--folder', default='~/Applications'); parser.add_argument('--desktop', action='store_true')
    args = parser.parse_args(); app = install(args.folder)
    print(f'Created {app}')
    if args.desktop and (link := desktop_link(app)): print(f'Created {link}')


if __name__ == '__main__': main()
