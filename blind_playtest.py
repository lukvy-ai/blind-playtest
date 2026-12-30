#!/usr/bin/env python3
"""Let an AI play your browser game by looking at the screen. The game stands still while the AI thinks.

  python3 blind_playtest.py open  <room> <url> [--size 390x844] [--chrome PATH] [--no-sandbox] [--allow-js]
  python3 blind_playtest.py do    <room> '<steps>'
  python3 blind_playtest.py close <room>

<room> is a folder for this session. Pictures are saved there. <url> is a file: or localhost address.
Set the browser with --chrome or the environment variable CHROME.

<steps> is a JSON list. Steps run in order, in real time. When the last one is done, the game stops again.
  {"click": [x, y]}                      move there and click
  {"drag": [[x, y], [x, y]], "ms": 500}  press at the first point, move through the others, let go
  {"down": [x, y]}  {"move": [x, y], "ms": 300}  {"up": [x, y]}     the same in separate steps
  {"key": "ArrowLeft", "ms": 80}         press a key and hold it for ms
  {"keydown": "d"}  {"keyup": "d"}       hold a key while you do other steps
  {"wait": 1.5}                          let the game run, in seconds (60 at most)
  {"shot": "a"}                          save the screen as <room>/a.png
  {"film": "b", "n": 6, "every": 0.3}    save b0.png to b5.png, 0.3 seconds apart
  {"js": "..."}                          run code in the page; only after "open --allow-js"
Example: python3 blind_playtest.py do room '[{"click": [195, 420]}, {"wait": 1}, {"shot": "a"}]'

If "do" is cut off, its steps still run to the end. Take a picture before you repeat them.
Page errors are saved in <room>/errors.txt. A session nobody uses closes after 40 minutes.
Needs Python 3 and Chrome, Chromium or chrome-headless-shell. Tested on Linux with Python 3.12."""
import argparse, base64, json, os, re, select, shutil, signal, socket, subprocess, sys, tempfile, time
from urllib.parse import urlsplit

IDLE = 40 * 60    # seconds until an unused session closes
ANSWER = 30       # seconds to wait for one answer from the browser
HOSTS = ('localhost', '127.0.0.1')
BROWSERS = ('chrome-headless-shell', 'google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser')
STEPS = ('click', 'drag', 'down', 'move', 'up', 'key', 'keydown', 'keyup', 'wait', 'shot', 'film', 'js')
KEYS = {  # name: (code, number, text)
    'ArrowLeft': ('ArrowLeft', 37, ''), 'ArrowUp': ('ArrowUp', 38, ''), 'ArrowRight': ('ArrowRight', 39, ''),
    'ArrowDown': ('ArrowDown', 40, ''), 'Enter': ('Enter', 13, '\r'), ' ': ('Space', 32, ' '), 'Escape': ('Escape', 27, ''),
    'Tab': ('Tab', 9, ''), 'Backspace': ('Backspace', 8, ''), 'Shift': ('ShiftLeft', 16, ''), 'Control': ('ControlLeft', 17, ''),
    ';': ('Semicolon', 186, ';'), '=': ('Equal', 187, '='), ',': ('Comma', 188, ','), '-': ('Minus', 189, '-'), '.': ('Period', 190, '.'), '/': ('Slash', 191, '/'),
    '`': ('Backquote', 192, '`'), '[': ('BracketLeft', 219, '['), '\\': ('Backslash', 220, '\\'), ']': ('BracketRight', 221, ']'), "'": ('Quote', 222, "'")}

# Runs in the page before the game does. stop() halts the clocks, timers, frames, CSS animations and Web Audio;
# go() lets them continue where they were, so the game never sees the time in between.
CLOCK = r'''(() => {
  const now = performance.now.bind(performance), RealDate = Date, wallStart = Date.now() - performance.now();
  const frame = requestAnimationFrame.bind(window), noFrame = cancelAnimationFrame.bind(window);
  const later = setTimeout.bind(window), noLater = clearTimeout.bind(window);
  let lost = 0, stoppedAt = 0, stopped = false, id = 1e9, moving = [], sounding = [];
  const frames = new Map(), timers = new Map(), sounds = [];
  const gameNow = () => (stopped ? stoppedAt : now()) - lost;
  const gameWall = () => Math.round(wallStart + gameNow());
  const eventTime = Object.getOwnPropertyDescriptor(Event.prototype, 'timeStamp').get;

  performance.now = gameNow;
  RealDate.now = gameWall;
  Object.defineProperty(Event.prototype, 'timeStamp', { configurable: true, get() { return eventTime.call(this) - lost; } });
  window.Date = new Proxy(RealDate, {
    construct: (D, args, target) => Reflect.construct(D, args.length ? args : [gameWall()], target),
    apply: () => new RealDate(gameWall()).toString()
  });

  const askFrame = (key, f) => { f.handle = frame(() => { frames.delete(key); f.run(gameNow()); }); };
  window.requestAnimationFrame = run => { const f = { run }; frames.set(++id, f); if (!stopped) askFrame(id, f); return id; };
  window.cancelAnimationFrame = key => { const f = frames.get(key); if (f) { noFrame(f.handle); frames.delete(key); } };

  const start = (key, t) => {
    t.since = now();
    t.handle = later(() => {
      if (t.repeat === null) timers.delete(key); else { t.left = t.repeat; start(key, t); }
      if (typeof t.run === 'function') t.run(...t.args); else (0, eval)(t.run);
    }, t.left);
  };
  const timer = repeats => (run, ms, ...args) => {
    const left = Math.max(0, Number(ms) || 0), t = { run, args, left, repeat: repeats ? Math.max(4, left) : null };
    timers.set(++id, t); if (!stopped) start(id, t); return id;
  };
  window.setTimeout = timer(false); window.setInterval = timer(true);
  window.clearTimeout = window.clearInterval = key => { const t = timers.get(key); if (t) { noLater(t.handle); timers.delete(key); } };

  for (const name of ['AudioContext', 'webkitAudioContext']) {
    const Real = window[name];
    if (Real) window[name] = class extends Real { constructor(...a) { super(...a); sounds.push(this); } };
  }
  const inFrames = what => { for (let i = 0; i < window.length; i++) try { window[i].__blindPlaytest[what](); } catch (e) { /* a frame from another address */ } };
  window.__blindPlaytest = {
    isStopped: () => stopped,
    stop() {
      inFrames('stop');
      if (stopped) return;
      stoppedAt = now(); stopped = true;
      for (const f of frames.values()) noFrame(f.handle);
      for (const t of timers.values()) { noLater(t.handle); t.left = Math.max(0, t.left - (stoppedAt - t.since)); }
      moving = document.getAnimations().filter(a => a.playState === 'running').map(a => [a, a.playbackRate]);
      moving.forEach(([a]) => { a.playbackRate = 0; });  // pause() would overrule the page's own animation-play-state
      sounding = sounds.filter(c => c.state === 'running'); sounding.forEach(c => c.suspend());
    },
    go() {
      inFrames('go');
      if (!stopped) return;
      lost += now() - stoppedAt; stopped = false;
      for (const [key, f] of frames) askFrame(key, f);
      for (const [key, t] of timers) start(key, t);
      moving.forEach(([a, rate]) => { a.playbackRate = rate; }); sounding.forEach(c => c.resume());
    }
  };
  try { if (parent !== window && parent.__blindPlaytest.isStopped()) window.__blindPlaytest.stop(); } catch (e) { /* not our frame */ }
})()'''


class Browser:
    """One headless Chrome with one page, driven through the DevTools pipe."""

    def __init__(self, chrome, url, width, height, no_sandbox, room):
        self.room, self.buf, self.last_id, self.session, self.dialogs = room, b'', 0, None, []
        self.profile = tempfile.TemporaryDirectory(prefix='blind-playtest-', ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory(prefix='blind-playtest-')
        from_us, self.to_chrome = os.pipe()
        self.from_chrome, to_us = os.pipe()

        def pipes():  # Chrome reads commands from 3 and answers on 4
            a, b = os.dup(from_us), os.dup(to_us)
            os.dup2(a, 3); os.dup2(b, 4)

        args = [chrome, '--headless=new', '--remote-debugging-pipe', '--user-data-dir=' + self.profile.name,
                '--no-first-run', '--mute-audio', '--autoplay-policy=no-user-gesture-required', f'--window-size={width},{height}',
                # Names do not resolve and everything else goes to a proxy that does not exist. Only this computer can be reached.
                '--host-resolver-rules=MAP * ~NOTFOUND , ' + ' , '.join('EXCLUDE ' + h for h in HOSTS), '--proxy-server=http://127.0.0.1:9']
        if no_sandbox: args.append('--no-sandbox')
        self.process = subprocess.Popen(args + ['about:blank'], preexec_fn=pipes, close_fds=False, stdin=subprocess.DEVNULL)
        os.close(from_us); os.close(to_us)
        try: self.open_page(url, width, height)
        except Exception: self.close(); raise

    def open_page(self, url, width, height):
        target = self.call('Target.createTarget', url='about:blank')['targetId']
        self.session = self.call('Target.attachToTarget', targetId=target, flatten=True)['sessionId']
        self.call('Page.enable'); self.call('Runtime.enable')
        self.call('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=False)
        self.call('Page.addScriptToEvaluateOnNewDocument', source=CLOCK)
        failed = self.call('Page.navigate', url=url).get('errorText')
        if failed: raise RuntimeError(f'cannot open {url}: {failed}')

    def receive(self, until):
        while b'\0' not in self.buf:
            if not select.select([self.from_chrome], [], [], max(0, until - time.monotonic()))[0]:
                raise TimeoutError(f'the browser did not answer in {ANSWER} seconds' + ''.join('; ' + d for d in self.dialogs[-1:]))
            data = os.read(self.from_chrome, 1 << 16)
            if not data: raise RuntimeError('the browser has closed')
            self.buf += data
        raw, self.buf = self.buf.split(b'\0', 1)
        message = json.loads(raw)
        p = message.get('params', {})
        if message.get('method') == 'Runtime.exceptionThrown':
            d = p['exceptionDetails']; self.error(d.get('exception', {}).get('description') or d.get('text', 'error'))
        if message.get('method') == 'Runtime.consoleAPICalled' and p['type'] == 'error':
            self.error('console.error ' + ' '.join(str(a.get('value', a.get('description', ''))) for a in p['args']))
        if message.get('method') == 'Page.javascriptDialogOpening':  # it would block everything, so press OK at once
            self.dialogs.append(f'{p["type"]} box, OK was pressed: {p["message"][:500]}')
            self.send('Page.handleJavaScriptDialog', accept=True, promptText=p.get('defaultPrompt', ''))
        return message

    def rest(self, seconds):
        """Wait, but keep reading, so that an alert is answered while the game runs."""
        until = time.monotonic() + seconds
        while True:
            left = until - time.monotonic()
            if left <= 0: return
            if b'\0' in self.buf or select.select([self.from_chrome], [], [], left)[0]: self.receive(time.monotonic() + ANSWER)

    def error(self, text):
        with open(os.path.join(self.room, 'errors.txt'), 'a', encoding='utf-8') as f: f.write(text[:2000] + '\n')

    def send(self, method, **params):
        self.last_id += 1
        message = {'id': self.last_id, 'method': method, 'params': params}
        if self.session: message['sessionId'] = self.session
        data = json.dumps(message).encode() + b'\0'
        try:
            while data: data = data[os.write(self.to_chrome, data):]
        except BrokenPipeError: raise RuntimeError('the browser has closed') from None
        return self.last_id

    def call(self, method, **params):
        wanted = self.send(method, **params)
        until = time.monotonic() + ANSWER
        while True:
            answer = self.receive(until)
            if answer.get('id') == wanted:
                if 'error' in answer: raise RuntimeError(method + ': ' + answer['error'].get('message', ''))
                return answer['result']

    def js(self, code):
        r = self.call('Runtime.evaluate', expression=code, awaitPromise=True, returnByValue=True, userGesture=True)
        if 'exceptionDetails' in r: raise RuntimeError('js: ' + r['exceptionDetails'].get('exception', {}).get('description', 'error')[:300])
        return r['result'].get('value')

    def close(self):
        if self.process.poll() is None: self.process.terminate()
        try: self.process.wait(5)
        except subprocess.TimeoutExpired: self.process.kill(); self.process.wait()
        self.profile.cleanup()


class Player:
    """Turns steps into real mouse and key events."""

    def __init__(self, browser, room, width, height, allow_js):
        self.b, self.room, self.allow_js = browser, room, allow_js
        self.at, self.held, self.modifiers, self.played = [width / 2, height / 2], False, 0, 1.5

    def mouse(self, kind, x, y):
        button = 'left' if self.held or kind != 'mouseMoved' else 'none'
        self.b.call('Input.dispatchMouseEvent', type=kind, x=x, y=y, button=button, buttons=1 if self.held else 0, clickCount=0 if kind == 'mouseMoved' else 1)
        self.at = [x, y]

    def glide(self, points, ms):
        begin, each = time.monotonic(), ms / len(points)
        for i, (x, y) in enumerate(points):
            x0, y0 = self.at; n = max(1, int(each / 16))
            for j in range(1, n + 1):
                self.mouse('mouseMoved', x0 + (x - x0) * j / n, y0 + (y - y0) * j / n)
                time.sleep(max(0, begin + (i + j / n) * each / 1000 - time.monotonic()))

    def press(self, p): self.glide([p], 120); self.held = True; self.mouse('mousePressed', *p)
    def release(self): self.held = False; self.mouse('mouseReleased', *self.at)

    def key(self, name, down):
        plain = name.isascii() and name.isalnum()
        code, number, text = KEYS.get(name) or (('Digit' if name.isdigit() else 'Key') + name.upper() if plain else '', ord(name.upper()) if plain else 0, name)
        bit = {'Control': 2, 'Shift': 8}.get(name, 0)
        self.modifiers = self.modifiers | bit if down else self.modifiers & ~bit
        extra = {'text': text} if down and text else {}
        self.b.call('Input.dispatchKeyEvent', type='keyUp' if not down else 'keyDown' if text else 'rawKeyDown', key=name, code=code, windowsVirtualKeyCode=number, modifiers=self.modifiers, **extra)

    def shot(self, name):
        data = self.b.call('Page.captureScreenshot', format='png')['data']
        with open(os.path.join(self.room, name + '.png'), 'wb') as f: f.write(base64.b64decode(data))

    def run(self, steps):
        out, begin = [], time.monotonic()
        self.b.js('__blindPlaytest.go()')
        try:
            for s in steps:
                kind = next(k for k in STEPS if k in s); v = s[kind]
                if kind == 'click': self.press(v); time.sleep(.06); self.release()
                elif kind == 'drag': self.press(v[0]); self.glide(v[1:], s.get('ms', 500)); self.release()
                elif kind == 'down': self.press(v)
                elif kind == 'move': self.glide(v if isinstance(v[0], list) else [v], s.get('ms', 300))
                elif kind == 'up': self.glide([v], 60); self.release()
                elif kind == 'key': self.key(v, True); self.b.rest(s.get('ms', 60) / 1000); self.key(v, False)
                elif kind in ('keydown', 'keyup'): self.key(v, kind == 'keydown')
                elif kind == 'wait': self.b.rest(v)
                elif kind == 'shot': self.shot(v)
                elif kind == 'film':
                    for i in range(s.get('n', 6)):
                        if i: self.b.rest(s.get('every', .3))
                        self.shot(v + str(i))
                elif kind == 'js': out.append('js: ' + json.dumps(self.b.js(v), ensure_ascii=False)[:2000])
        finally:
            self.b.js('__blindPlaytest.stop()')
            self.played += time.monotonic() - begin
        out += self.b.dialogs; self.b.dialogs = []
        return out + [f'ok, the game has run for {self.played:.1f} s and is stopped']


def check(steps, allow_js):
    """Say what is wrong with the steps before any of them runs."""
    def bad(i, why): raise ValueError(f'step {i + 1}: {why}. Nothing was done.')
    def number(v): return isinstance(v, (int, float)) and not isinstance(v, bool)
    def point(p): return isinstance(p, list) and len(p) == 2 and all(map(number, p))
    if not isinstance(steps, list) or not steps: raise ValueError('steps must be a JSON list, such as [{"wait": 1}, {"shot": "a"}]')
    for i, s in enumerate(steps):
        kinds = [k for k in STEPS if k in s] if isinstance(s, dict) else []
        if len(kinds) != 1: bad(i, 'use exactly one of ' + ', '.join(STEPS))
        kind = kinds[0]; v = s[kind]
        if kind in ('click', 'down', 'up') and not point(v): bad(i, f'"{kind}" needs [x, y]')
        if kind == 'move' and not (point(v) or isinstance(v, list) and v and all(map(point, v))): bad(i, '"move" needs [x, y] or a list of points')
        if kind == 'drag' and not (isinstance(v, list) and len(v) > 1 and all(map(point, v))): bad(i, '"drag" needs two or more points')
        if kind in ('key', 'keydown', 'keyup') and not (isinstance(v, str) and (v in KEYS or len(v) == 1)): bad(i, 'a key is one character or one of ' + ', '.join(repr(k) for k in KEYS))
        if kind == 'wait' and not (number(v) and 0 <= v <= 60): bad(i, '"wait" needs 0 to 60 seconds')
        if kind in ('shot', 'film') and not (isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,60}', v)): bad(i, 'a picture name has only letters, digits, - and _')
        if kind == 'film' and not (isinstance(s.get('n', 6), int) and 1 <= s.get('n', 6) <= 60 and number(s.get('every', .3)) and 0 <= s.get('every', .3) <= 10): bad(i, '"n" is 1 to 60 and "every" is 0 to 10 seconds')
        if 'ms' in s and not (number(s['ms']) and 0 <= s['ms'] <= 60000): bad(i, '"ms" is 0 to 60000')
        if kind == 'js' and not allow_js: bad(i, '"js" is off. A blind player only looks and presses')


def serve(room, a):
    """The background process: keeps the browser open and answers "do" and "close"."""
    width, height = map(int, a.size.split('x'))
    browser = Browser(a.chrome, a.url, width, height, a.no_sandbox, room)
    folder = tempfile.mkdtemp(prefix='bp-')  # a socket needs a short path, and the room may have a long one
    path, state = os.path.join(folder, 's'), os.path.join(room, 'session.json')
    try:
        player = Player(browser, room, width, height, a.allow_js)
        browser.rest(1.5)
        browser.js('__blindPlaytest.stop()')
        listener = socket.socket(socket.AF_UNIX); listener.bind(path); listener.listen(1); listener.settimeout(IDLE)
        with open(state + '.new', 'w') as f: json.dump({'socket': path, 'pid': os.getpid()}, f)
        os.replace(state + '.new', state)
        while True:
            try: c, _ = listener.accept()
            except socket.timeout: break
            c.settimeout(10); steps = None
            try:  # whoever asked may be gone before the answer; the game must live on
                with c.makefile('rb') as f: steps = json.loads(f.readline())
                try:
                    if steps == 'close': browser.close(); answer = {'ok': ['closed']}
                    else: check(steps, a.allow_js); answer = {'ok': player.run(steps)}
                except Exception as e: answer = {'error': str(e) or repr(e)}
                c.sendall(json.dumps(answer).encode() + b'\n')
            except (OSError, ValueError): pass
            finally: c.close()
            if steps == 'close': break
    finally:
        browser.close()
        for p in (state, path):
            if os.path.exists(p): os.unlink(p)
        os.rmdir(folder)


def alive(state):
    try:
        with open(state) as f: path = json.load(f)['socket']
        with socket.socket(socket.AF_UNIX) as s: s.connect(path)
        return True
    except (FileNotFoundError, ConnectionRefusedError, ValueError): return False
    except OSError: return True


def send(room, message):
    try:
        with open(os.path.join(room, 'session.json')) as f: path = json.load(f)['socket']
        s = socket.socket(socket.AF_UNIX); s.connect(path)
    except (FileNotFoundError, ConnectionRefusedError, ValueError): sys.exit(f'no open session in {room}. Start one with "open".')
    except OSError as e: sys.exit(f'cannot reach the session: {e}. If your AI runs commands in a sandbox, let it use the network.')
    with s, s.makefile('rwb') as f:
        f.write(json.dumps(message).encode() + b'\n'); f.flush(); line = f.readline()
    if not line: sys.exit('the session ended without an answer; see log.txt in the room')
    answer = json.loads(line)
    if 'error' in answer: sys.exit('error: ' + answer['error'])
    print('\n'.join(answer['ok']))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    p.add_argument('command', choices=['open', 'do', 'close', '_serve'], metavar='command')
    p.add_argument('room'); p.add_argument('url', nargs='?', metavar='url or steps')
    p.add_argument('--size', default='1280x720'); p.add_argument('--chrome', default=os.environ.get('CHROME'))
    p.add_argument('--no-sandbox', action='store_true', help='needed by Chrome in some containers'); p.add_argument('--allow-js', action='store_true')
    a = p.parse_args(); room = os.path.abspath(a.room)
    if a.command == '_serve':
        try: return serve(room, a)
        except Exception as e: sys.exit(str(e) or repr(e))
    if a.command == 'close': return send(room, 'close')
    if a.url is None: p.error('open needs a url, do needs steps')
    if a.command == 'do':
        try: steps = json.loads(a.url)
        except ValueError as e: sys.exit(f'the steps are not valid JSON: {e}')
        return send(room, steps)
    u = urlsplit(a.url)
    if not (u.scheme == 'file' or u.scheme in ('http', 'https') and u.hostname in HOSTS): sys.exit('only file: and localhost addresses can be opened')
    if not re.fullmatch(r'[1-9]\d{1,3}x[1-9]\d{1,3}', a.size): sys.exit('--size looks like 390x844')
    a.chrome = shutil.which(a.chrome) if a.chrome else next(filter(None, map(shutil.which, BROWSERS)), None)
    if not a.chrome: sys.exit('no Chrome found. Give its path with --chrome or the environment variable CHROME.')
    os.makedirs(room, exist_ok=True); state, log = os.path.join(room, 'session.json'), os.path.join(room, 'log.txt')
    if os.path.exists(state) and not alive(state): os.unlink(state)
    if os.path.exists(state): sys.exit(f'{a.room} already has a session. Close it, or use another folder.')
    if os.path.exists(os.path.join(room, 'errors.txt')): os.unlink(os.path.join(room, 'errors.txt'))
    command = [sys.executable, os.path.abspath(__file__), '_serve', room, a.url, '--size', a.size, '--chrome', a.chrome]
    command += ['--no-sandbox'] * a.no_sandbox + ['--allow-js'] * a.allow_js
    with open(log, 'w') as f: child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=f, stderr=f, start_new_session=True)
    until = time.monotonic() + 60
    while time.monotonic() < until and child.poll() is None:
        if os.path.exists(state): return print(f'opened. The game has run for 1.5 s and is stopped. Pictures will be in {a.room}')
        time.sleep(.1)
    if child.poll() is None: os.killpg(child.pid, signal.SIGTERM)
    with open(log) as f: sys.exit('could not open the page. The end of log.txt:\n' + f.read()[-1200:])


if __name__ == '__main__': main()
