"""
QRIS Speaker Listener (cross-platform)
- Auto-load .env (file override env OS)
- gTTS via library (tidak butuh gtts-cli di PATH)
- Windows: MCI built-in (no extra deps)
- Termux: termux-tts-speak + wake-lock (anti doze)
- Mac/Linux: afplay/mpg123/ffplay

Jalan:
  py listener.py
"""

import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import websocket  # pip install websocket-client


# === Auto-load .env ===
def load_env_file():
    script_dir = Path(__file__).parent
    candidates = [
        Path.cwd() / '.env',
        Path.cwd() / '.env.local',
        script_dir / '.env',
        script_dir / '.env.local',
        script_dir.parent / '.env',
        script_dir.parent / '.env.local',
        script_dir.parent / 'vercel' / '.env.local',
        Path.home() / '.qris-speaker' / '.env',
    ]
    for env_path in candidates:
        if not env_path.exists():
            continue
        try:
            loaded = 0
            with open(env_path, 'r', encoding='utf-8-sig') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    if '=' not in line:
                        continue
                    key, _, value = line.partition('=')
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key:
                        os.environ[key] = value
                        loaded += 1
            print(f'📁 Loaded {loaded} vars from: {env_path}')
            return env_path
        except Exception as e:
            print(f'⚠️  Gagal load {env_path}: {e}')
    return None


def preview_env_file(env_path):
    if not env_path or not Path(env_path).exists():
        return
    print('📄 Isi env file (secrets disensor):')
    print('-' * 60)
    try:
        with open(env_path, 'r', encoding='utf-8-sig') as f:
            for line in f:
                line = line.rstrip()
                if any(line.startswith(k + '=') for k in
                       ['MIDTRANS_SERVER_KEY', 'WEBHOOK_AUTH_TOKEN', 'NTFY_TOKEN']):
                    val = line.split('=', 1)[1]
                    masked = val[:8] + '...' + val[-4:] if len(val) > 12 else '***'
                    print(f'{line.split("=")[0]}={masked}')
                else:
                    print(line)
    except Exception as e:
        print(f'(gagal baca: {e})')
    print('-' * 60)


ENV_PATH = load_env_file()

NTFY_TOPIC = os.environ.get('NTFY_TOPIC', '').strip()
if not NTFY_TOPIC:
    print('❌ NTFY_TOPIC belum di-set!')
    print('   Buat/edit file vercel/.env.local dengan baris:')
    print('   NTFY_TOPIC=qris-warung-anda-abc123def')
    sys.exit(1)

if len(NTFY_TOPIC) < 8:
    print(f'⚠️  Topic "{NTFY_TOPIC}" terlalu pendek ({len(NTFY_TOPIC)} chars).')
if len(NTFY_TOPIC) > 64:
    print(f'⚠️  Topic terlalu panjang ({len(NTFY_TOPIC)} chars).')

IS_TERMUX = 'com.termux' in os.environ.get('HOME', '') or shutil.which('termux-tts-speak') is not None
IS_WINDOWS = platform.system() == 'Windows'
IS_MAC = platform.system() == 'Darwin'
IS_LINUX = platform.system() == 'Linux'

HOME = Path(os.environ.get('HOME', str(Path.home())))
WORK_DIR = HOME / '.qris-speaker'
WORK_DIR.mkdir(parents=True, exist_ok=True)

DEDUP_FILE = WORK_DIR / 'processed_orders.txt'
AUDIO_FILE = WORK_DIR / 'announce.mp3'
SOUND_LOCK = threading.Lock()
RUNNING = True
RECONNECT_DELAYS = [3, 5, 10, 20, 30, 60]


# === Windows MCI Player ===
def play_with_mci(audio_path: str) -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        winmm = ctypes.WinDLL('winmm')
        mciSendStringW = winmm.mciSendStringW
        mciSendStringW.restype = wintypes.DWORD
        mciSendStringW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR,
                                   wintypes.UINT, wintypes.HWND]
        alias = 'qris_audio'
        path = str(audio_path).replace('/', '\\')
        open_cmd = f'open "{path}" type mpegvideo alias {alias}'
        play_cmd = f'play {alias} wait'
        close_cmd = f'close {alias}'
        err_buf = ctypes.create_unicode_buffer(256)
        r = mciSendStringW(open_cmd, None, 0, None)
        if r != 0:
            mciSendStringW(f'error {r}', err_buf, 256, None)
            print(f'❌ MCI open error: {err_buf.value}')
            return False
        mciSendStringW(play_cmd, None, 0, None)
        mciSendStringW(close_cmd, None, 0, None)
        return True
    except Exception as e:
        print(f'❌ MCI play error: {e}')
        return False


def acquire_wake_lock():
    if not IS_TERMUX:
        return False
    try:
        subprocess.run(['termux-wake-lock'], check=True, timeout=5)
        print('🔒 Wake lock acquired (Termux anti-doze)')
        return True
    except Exception as e:
        print(f'⚠️  Wake lock gagal: {e}')
        return False


def release_wake_lock():
    if not IS_TERMUX:
        return
    try:
        subprocess.run(['termux-wake-unlock'], check=True, timeout=5)
        print('🔓 Wake lock released')
    except Exception:
        pass


def notify(title: str, text: str):
    if IS_TERMUX:
        try:
            subprocess.run(
                ['termux-notification', '-t', title, '-c', text, '--priority', 'high'],
                timeout=5,
            )
        except Exception:
            pass
    elif IS_MAC:
        try:
            subprocess.run(['osascript', '-e',
                            f'display notification "{text}" with title "{title}"'],
                           timeout=5)
        except Exception:
            pass
    elif IS_LINUX:
        try:
            subprocess.run(['notify-send', title, text], timeout=5)
        except Exception:
            pass


def is_processed(order_id: str) -> bool:
    try:
        with open(DEDUP_FILE) as f:
            lines = f.read().splitlines()
        return order_id in lines[-500:]
    except FileNotFoundError:
        return False


def mark_processed(order_id: str):
    with open(DEDUP_FILE, 'a') as f:
        f.write(order_id + '\n')


def play_with_system_player(audio_path: str) -> bool:
    if IS_MAC:
        if shutil.which('afplay'):
            try:
                subprocess.run(['afplay', audio_path], check=True, timeout=15)
                return True
            except Exception:
                pass
    elif IS_LINUX:
        for player in ['mpg123', 'ffplay', 'paplay']:
            if shutil.which(player):
                try:
                    cmd = [player, '-q', audio_path] if player == 'mpg123' else \
                          [player, '-nodisp', '-autoexit', audio_path] if player == 'ffplay' else \
                          [player, audio_path]
                    subprocess.run(cmd, check=True, timeout=15)
                    return True
                except Exception:
                    pass
    elif IS_WINDOWS:
        if shutil.which('ffplay'):
            try:
                subprocess.run(['ffplay', '-nodisp', '-autoexit', audio_path],
                               check=True, timeout=15)
                return True
            except Exception:
                pass
    return False


def speak(text: str):
    with SOUND_LOCK:
        print(f'🔊 {text}', flush=True)
        if IS_TERMUX:
            try:
                subprocess.run(
                    ['termux-tts-speak', '-l', 'id', text],
                    check=True, timeout=15,
                )
                return
            except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
                pass

        # === gTTS via library ===
        try:
            from gtts import gTTS
            tts = gTTS(text=text, lang='id', slow=False)
            tts.save(str(AUDIO_FILE))
        except ImportError:
            print('❌ gTTS tidak terinstall. Install: pip install gTTS')
            return
        except Exception as e:
            print(f'❌ gTTS error: {e}')
            return

        if play_with_mci(str(AUDIO_FILE)):
            return
        if play_with_system_player(str(AUDIO_FILE)):
            return
        print(f'❌ Tidak ada audio player tersedia')
        print(f'   Audio di-generate di: {AUDIO_FILE}')


def handle_signal(signum, frame):
    global RUNNING
    print(f'\n🛑 Signal {signum} diterima, shutdown...')
    RUNNING = False
    release_wake_lock()
    sys.exit(0)


signal.signal(signal.SIGINT, handle_signal)
signal.signal(signal.SIGTERM, handle_signal)


def on_open(ws):
    print(f'\n✅ Terhubung ke ntfy.sh topic: {NTFY_TOPIC}')
    print(f'🎧 Menunggu pembayaran masuk... (Ctrl+C untuk keluar)\n')
    notify('QRIS Speaker', 'Listener aktif')


def on_message(ws, message):
    try:
        data = json.loads(message)
        if data.get('event') != 'message':
            return
        tags = data.get('tags', [])
        order_id = None
        for t in tags:
            if isinstance(t, str) and t.startswith('oid:'):
                order_id = t[4:]
                break
        text = data.get('message', '').strip()
        if not text:
            return
        if order_id and is_processed(order_id):
            print(f'⏭️  Duplicate order {order_id}, skip')
            return
        if order_id:
            mark_processed(order_id)
        threading.Thread(target=speak, args=(text,), daemon=True).start()
    except Exception as e:
        print(f'❌ Parse error: {e}')


def on_error(ws, error):
    print(f'\n❌ WebSocket error: {error}')


def on_close(ws, code, msg):
    print(f'\n⚠️ Koneksi ditutup (code={code}, msg={msg})')


def start_ws_with_retry():
    delay_idx = 0
    # Header auth untuk ntfy.sh (kalau pakai token)
    headers = []
    ntfy_token = os.environ.get('NTFY_TOKEN', '').strip()
    if ntfy_token:
        import base64
        auth = base64.b64encode(f':{ntfy_token}'.encode()).decode()
        headers.append(f'Authorization: Basic {auth}')
        print(f'🔐 Pakai ntfy token auth')

    while RUNNING:
        url = f'wss://ntfy.sh/{NTFY_TOPIC}/ws'
        ws = websocket.WebSocketApp(
            url,
            header=headers,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
        )
        try:
            ws.run_forever(ping_interval=20, ping_timeout=10)
        except Exception as e:
            print(f'❌ WS crash: {e}')
        if not RUNNING:
            break
        delay = RECONNECT_DELAYS[min(delay_idx, len(RECONNECT_DELAYS) - 1)]
        print(f'Reconnect dalam {delay} detik...')
        time.sleep(delay)
        delay_idx += 1


if __name__ == '__main__':
    print('=' * 60)
    print('  QRIS Speaker Listener')
    print('=' * 60)
    print(f'🏠 Platform : {platform.system()} {"(Termux)" if IS_TERMUX else ""}')
    print(f'🏠 Work dir : {WORK_DIR}')
    if ENV_PATH:
        print(f'📁 Env file : {ENV_PATH}')
        preview_env_file(ENV_PATH)
    else:
        print(f'📁 Env file : (tidak ditemukan, pakai OS env)')
    print(f'🎯 Topic    : {NTFY_TOPIC}  ({len(NTFY_TOPIC)} chars)')
    print(f'💾 Dedup    : {DEDUP_FILE}')
    if IS_TERMUX:
        print(f'🔊 TTS      : termux-tts-speak (fallback: gTTS)')
    elif IS_WINDOWS:
        print(f'🔊 TTS      : gTTS lib + MCI (Windows built-in)')
    elif IS_MAC:
        print(f'🔊 TTS      : gTTS lib + afplay (Mac built-in)')
    else:
        print(f'🔊 TTS      : gTTS lib + system player (Linux)')
    print('=' * 60 + '\n')

    acquire_wake_lock()
    start_ws_with_retry()