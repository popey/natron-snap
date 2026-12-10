#!/usr/bin/env python3
"""Require a rendered installed window, clean quit and reopening on X11."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from PIL import ImageGrab, ImageStat

assert os.environ.get('NATRON_DISPOSABLE_TEST') == '1', 'Use a disposable test account'
assert not (Path.home()/'snap/natron/current/.config').exists(), 'Refusing to use an existing profile'
results = Path('test-results/desktop').resolve()
results.mkdir(parents=True, exist_ok=True)
result = {'passed': False, 'checks': []}

def xdo(*args, check=True):
    return subprocess.run(['xdotool', *args], capture_output=True, text=True, check=check).stdout.strip()

def accept_appearance(attempt):
    appearance = xdo('search', '--onlyvisible', '--name', '^Appearance$', check=False)
    if not appearance:
        return False
    # This migration prompt can appear on reopening the owned fresh profile.
    # No is its default button; retain the actual prompt before dismissing it.
    ImageGrab.grab(xdisplay=os.environ['DISPLAY']).save(results/f'appearance-dialog-{attempt}.png')
    xdo('windowactivate', '--sync', appearance.splitlines()[-1])
    xdo('key', '--clearmodifiers', 'Return')
    deadline = time.monotonic() + 15
    while xdo('search', '--onlyvisible', '--name', '^Appearance$', check=False):
        assert time.monotonic() < deadline, 'Appearance prompt did not close'
        time.sleep(0.2)
    result['checks'].append(f'launch {attempt}: kept existing appearance in owned profile')
    return True

try:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        ready = subprocess.run(['xprop', '-root', '_NET_SUPPORTED'], capture_output=True, text=True)
        if '_NET_ACTIVE_WINDOW' in ready.stdout:
            break
        time.sleep(0.2)
    else:
        raise AssertionError('Window manager never became ready')
    with tempfile.TemporaryDirectory(prefix='natron-desktop-check-', dir=Path.home()) as temporary:
        env = dict(os.environ, XDG_CONFIG_HOME=str(Path(temporary) / 'config'),
                   XDG_DATA_HOME=str(Path(temporary) / 'data'))
        version_check = subprocess.run(['snap','run','natron','--version'], env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
        version = version_check.stdout
        (results/'version.txt').write_text(version)
        # Upstream 2.5.0 CLArgs::parse deliberately returns1 after --version.
        assert version_check.returncode == 1, f'Unexpected version exit: {version}'
        assert not any(text in version for text in ('undefined symbol:', 'symbol lookup error:', 'Failed to load module:')), version
        actual = re.search(r'^Natron Version (\d+\.\d+(?:\.\d+)?)', version, re.M)
        expected = re.search(r"^version: ['\"]?(\d+\.\d+\.\d+)", Path('snap/snapcraft.yaml').read_text(), re.M)
        assert actual and expected, version
        normalize = lambda value: tuple((value.split('.')+['0']*3)[:3])
        assert normalize(actual.group(1)) == normalize(expected.group(1)), version
        result['checks'].append('installed application version matches recipe release')
        for attempt in (1, 2):
            with (results / f'launch-{attempt}.log').open('w') as log:
                process = subprocess.Popen(['snap', 'run', 'natron'], env=env, stdout=log, stderr=subprocess.STDOUT)
                try:
                    deadline = time.monotonic() + 60
                    window = None
                    while time.monotonic() < deadline:
                        assert process.poll() is None, f'Application exited: {process.returncode}'
                        windows = xdo('search', '--onlyvisible', '--name', 'Natron', check=False)
                        if windows:
                            window = windows.splitlines()[-1]
                            break
                        time.sleep(0.25)
                    assert window, 'Main window never appeared'
                    # First-run update consent is modal; closing it is not quitting
                    # the editor. Decline network update checks in this owned profile.
                    if attempt == 1:
                        deadline = time.monotonic() + 40
                        while time.monotonic() < deadline:
                            updates = xdo('search', '--onlyvisible', '--name', '^Updates$', check=False)
                            if updates:
                                xdo('windowactivate', '--sync', updates.splitlines()[-1])
                                xdo('key', '--clearmodifiers', 'alt+n')
                                break
                            assert process.poll() is None, 'Application exited during setup'
                            time.sleep(0.2)
                        else:
                            raise AssertionError('First-run update prompt did not appear')
                        deadline = time.monotonic()+15
                        while xdo('search', '--onlyvisible', '--name', '^Updates$', check=False):
                            assert time.monotonic() < deadline, 'Update prompt did not close after No'
                            time.sleep(0.2)
                        result['checks'].append('declined first-run update checks in owned profile')
                    # The startup splash also matches Natron and disappears when
                    # setup finishes. Resolve the managed editor afresh afterward.
                    deadline = time.monotonic() + 30
                    window = None
                    while time.monotonic() < deadline:
                        assert process.poll() is None, 'Application exited before editor readiness'
                        if accept_appearance(attempt):
                            continue
                        for candidate in xdo('search', '--onlyvisible', '--name', '^Natron$', check=False).splitlines():
                            kind = subprocess.run(['xprop', '-id', candidate, '_NET_WM_WINDOW_TYPE', 'WM_STATE'], capture_output=True, text=True)
                            # Qt's override-redirect splash also advertises NORMAL.
                            # Only the managed editor has the ICCCM Normal state.
                            if kind.returncode != 0 or '_NET_WM_WINDOW_TYPE_NORMAL' not in kind.stdout or 'window state: Normal' not in kind.stdout:
                                continue
                            geometry = subprocess.run(['xwininfo', '-id', candidate], capture_output=True, text=True)
                            if geometry.returncode != 0 or 'Override Redirect State: no' not in geometry.stdout:
                                continue
                            width = re.search(r'Width:\s*(\d+)', geometry.stdout)
                            height = re.search(r'Height:\s*(\d+)', geometry.stdout)
                            # The initial Qt splash can briefly be managed too.
                            # Require the editor's minimum dimensions before resizing.
                            if width and height and int(width.group(1)) >= 800 and int(height.group(1)) >= 500:
                                window = candidate
                                break
                        if window:
                            break
                        time.sleep(0.2)
                    assert window, 'Managed editor window never appeared'
                    xdo('windowactivate', '--sync', window)
                    time.sleep(5)
                    accept_appearance(attempt)
                    assert not xdo('search', '--onlyvisible', '--name', '^Updates$', check=False), 'Update prompt persisted or reappeared'
                    assert process.poll() is None, 'Application died after launch'
                    xdo('windowsize', window, '1200', '930')
                    xdo('windowmove', window, '20', '20')
                    time.sleep(2)
                    info = subprocess.check_output(['xwininfo', '-id', window], text=True)
                    (results/f'editor-{attempt}.txt').write_text(info + subprocess.check_output(['xprop', '-id', window, 'WM_STATE', '_NET_WM_WINDOW_TYPE'], text=True))
                    assert 'Override Redirect State: no' in info, 'Selected an unmanaged splash instead of the editor'
                    keys = ('Absolute upper-left X', 'Absolute upper-left Y', 'Width', 'Height')
                    x, y, w, h = [int(re.search(re.escape(k)+r':\s*(-?\d+)', info).group(1)) for k in keys]
                    shot = ImageGrab.grab(bbox=(x, y, x+w, y+h), xdisplay=os.environ['DISPLAY'])
                    shot.save(results / f'window-{attempt}.png')
                    assert w >= 800 and h >= 500, (w,h)
                    assert max(ImageStat.Stat(shot.crop((40, 70, w-40, h-40)).convert('RGB')).stddev) > 5
                    result['checks'].append(f'launch {attempt}: correct title, render and survive')
                    # Ask the window manager to close this exact editor. Keyboard
                    # focus may move while Qt restores its layout on reopening.
                    subprocess.run(['wmctrl', '-ic', hex(int(window))], check=True)
                    # The new, test-owned Untitled project is marked dirty by
                    # Natron. Its close dialog defaults to Save; Tab selects
                    # Discard. Never run this against an existing user profile.
                    deadline = time.monotonic() + 15
                    while process.poll() is None and time.monotonic() < deadline:
                        discard = None
                        for candidate in xdo('search', '--onlyvisible', '--name', '^Natron$', check=False).splitlines():
                            props = subprocess.run(['xprop', '-id', candidate, '_NET_WM_WINDOW_TYPE', 'WM_TRANSIENT_FOR'], capture_output=True, text=True)
                            if '_NET_WM_WINDOW_TYPE_DIALOG' in props.stdout and hex(int(window)) in props.stdout:
                                discard = candidate
                                break
                        if discard:
                            ImageGrab.grab(xdisplay=os.environ['DISPLAY']).save(results/f'close-dialog-{attempt}.png')
                            xdo('windowactivate', '--sync', discard)
                            xdo('key', '--clearmodifiers', 'Tab', 'space')
                            result['checks'].append(f'launch {attempt}: discarded owned empty Untitled project')
                            break
                        time.sleep(0.2)
                    assert process.wait(timeout=15) == 0, 'Unclean close'
                    result['checks'].append(f'launch {attempt}: clean window close')
                finally:
                    if not result['passed'] and process.poll() is None:
                        ImageGrab.grab(xdisplay=os.environ['DISPLAY']).save(results/f'desktop-{attempt}.png')
                        (results/f'windows-{attempt}.txt').write_text(subprocess.check_output(['xwininfo','-root','-tree'],text=True))
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
            assert 'Traceback' not in (results / f'launch-{attempt}.log').read_text()
        result['passed'] = True
finally:
    (results / 'result.json').write_text(json.dumps(result, indent=2)+'\n')
print('Natron desktop checks passed')
