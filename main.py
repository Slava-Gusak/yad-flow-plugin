import sys

# Кодировки фиксируем ДО любых других импортов
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

import os
PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(PLUGIN_DIR, "lib"))

import re
import json
import base64
import ctypes
import hashlib
import msvcrt
import tempfile
import subprocess
import webbrowser
from ctypes import wintypes
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape, quoteattr
from flowlauncher import FlowLauncher
from urllib.parse import urlparse, urlunparse

# === НАСТРОЙКИ ПО УМОЛЧАНИЮ (меняются в настройках плагина в Flow) ===
DEFAULT_DOWNLOAD_DIR = os.path.join("%USERPROFILE%", "Music", "YandexMusic")
QUALITY_OPTIONS      = {"FLAC": "2", "AAC 192 kbps": "1", "AAC 64 kbps": "0"}
LYRICS_OPTIONS       = ("none", "text", "lrc")
COVER_RESOLUTION     = "original"
CONFIG_PATH          = os.path.join(PLUGIN_DIR, "config.json")
LIB_PATH             = os.path.join(PLUGIN_DIR, "lib")
# =====================================================================

YANDEX_MUSIC_HOSTS = {
    "music.yandex.ru", "music.yandex.com", "music.yandex.by",
    "music.yandex.kz", "music.yandex.uz",
}

# /artist/123/albums, /artist/123/tracks → /artist/123 (ymd понимает только последний вид)
ARTIST_RE = re.compile(r"^(.*/artist/\d+)")
# Старый формат плейлистов: ymd ждёт UUID, а здесь логин + номер
OLD_PLAYLIST_RE = re.compile(r"/users/([^/]+)/playlists/(\d+)$")
NEW_PLAYLIST_RE = re.compile(r"/playlists/([^/]+)$")

# Разбор вывода ymd для итоговой статистики
YMD_PROGRESS_RE    = re.compile(r"^\[(\d+)/(\d+)\]")
YMD_DOWNLOADING_RE = re.compile(r"\] Загружается ")
YMD_UNAVAILABLE_RE = re.compile(r"Трек .* не доступен для скачивания")

# Уведомления показываются от имени Flow Launcher
TOAST_APP_ID = "com.squirrel.FlowLauncher.Flow.Launcher"
ICON_PATH    = os.path.join(PLUGIN_DIR, "icon.png")

# Токен передаётся через переменную окружения, а не в командной строке,
# чтобы его не было видно в списке процессов
YMD_LAUNCHER = (
    "import os, sys, runpy; "
    "sys.argv = ['ymd'] + sys.argv[1:] + ['--token', os.environ.pop('YMD_TOKEN')]; "
    "runpy.run_module('ymd', run_name='__main__')"
)

# === ЛОКАЛИЗАЦИЯ ===
STRINGS = {
    "ru": {
        "enter_token":        "⚙️ Введите токен Яндекс Музыки",
        "enter_token_sub":    "Вставьте токен начинающийся с y0_...",
        "save_token_title":   "Сохранить токен: {token}...",
        "save_token_sub":     "Нажмите Enter чтобы сохранить токен (хранится в зашифрованном виде)",
        "reset_token_title":  "🔄 Сбросить токен",
        "reset_token_sub":    "Нажмите Enter чтобы удалить сохранённый токен",
        "paste_link":         "Вставьте ссылку на трек, альбом или плейлист",
        "paste_link_sub":     "Пример: yad https://music.yandex.ru/album/123/track/456",
        "bad_url":            "Некорректная ссылка",
        "bad_url_sub":        "Ожидается ссылка на music.yandex.ru",
        "download_title":     "⬇ Скачать {type}",
        "download_sub":       "{url}  →  {dir}",
        "clipboard_title":    "⬇ Скачать {type} из буфера обмена",
        "open_folder":        "📂 Открыть папку загрузок",
        "open_in_browser":    "🌐 Открыть в браузере",
        "notif_token_saved":  "Токен сохранён! Теперь вставляйте ссылки.",
        "notif_token_reset":  "Токен сброшен. Введите новый.",
        "notif_downloading":  "Скачивание: {type}...",
        "notif_done":         "{type} скачан успешно!",
        "notif_stats":        "Скачано: {done}",
        "notif_stats_skip":   "пропущено: {skipped}",
        "notif_stats_unavail": "недоступно: {unavailable}",
        "notif_nothing_new":  "Всё уже скачано, новых треков нет",
        "notif_error":        "Ошибка: {error}",
        "notif_launch_error": "Ошибка запуска: {error}",
        "notif_no_token":     "Токен не задан! Напишите yad y0_...",
        "notif_playlist_err": "Не удалось найти плейлист: {error}",
        "notif_busy":         "Эта ссылка уже скачивается",
        "notif_token_invalid": "Токен неверный — Яндекс его не принял. Проверьте и введите заново.",
        "notif_token_unchecked": "Токен сохранён, но проверить его не удалось (нет связи с Яндексом).",
        "btn_open_folder":    "Открыть папку",
        "type_track":         "трек",
        "type_album":         "альбом",
        "type_playlist":      "плейлист",
        "type_artist":        "артист",
        "type_unknown":       "объект",
    },
    "en": {
        "enter_token":        "⚙️ Enter your Yandex Music token",
        "enter_token_sub":    "Paste the token starting with y0_...",
        "save_token_title":   "Save token: {token}...",
        "save_token_sub":     "Press Enter to save the token (stored encrypted)",
        "reset_token_title":  "🔄 Reset token",
        "reset_token_sub":    "Press Enter to delete the saved token",
        "paste_link":         "Paste a link to a track, album or playlist",
        "paste_link_sub":     "Example: yad https://music.yandex.ru/album/123/track/456",
        "bad_url":            "Invalid link",
        "bad_url_sub":        "Expected a link to music.yandex.ru",
        "download_title":     "⬇ Download {type}",
        "download_sub":       "{url}  →  {dir}",
        "clipboard_title":    "⬇ Download {type} from clipboard",
        "open_folder":        "📂 Open downloads folder",
        "open_in_browser":    "🌐 Open in browser",
        "notif_token_saved":  "Token saved! Now paste your links.",
        "notif_token_reset":  "Token cleared. Enter a new one.",
        "notif_downloading":  "Downloading: {type}...",
        "notif_done":         "{type} downloaded successfully!",
        "notif_stats":        "Downloaded: {done}",
        "notif_stats_skip":   "skipped: {skipped}",
        "notif_stats_unavail": "unavailable: {unavailable}",
        "notif_nothing_new":  "Everything is already downloaded",
        "notif_error":        "Error: {error}",
        "notif_launch_error": "Launch error: {error}",
        "notif_no_token":     "Token not set! Type yad y0_...",
        "notif_playlist_err": "Playlist not found: {error}",
        "notif_busy":         "This link is already being downloaded",
        "notif_token_invalid": "Invalid token — Yandex rejected it. Check it and enter again.",
        "notif_token_unchecked": "Token saved, but it couldn't be verified (no connection to Yandex).",
        "btn_open_folder":    "Open folder",
        "type_track":         "track",
        "type_album":         "album",
        "type_playlist":      "playlist",
        "type_artist":        "artist",
        "type_unknown":       "item",
    },
}
# ===================


def get_flow_language() -> str:
    """
    Определяет язык Flow Launcher.
    Порядок поиска:
      1. Переменная окружения FLOW_LAUNCHER_LANGUAGE (есть в некоторых сборках)
      2. %APPDATA%/FlowLauncher/Settings/Settings.json → поле Language
      3. Язык интерфейса Windows (если в Flow выбран системный язык)
      4. Фоллбэк: 'en'
    """
    # 1. Переменная окружения
    env_lang = os.environ.get("FLOW_LAUNCHER_LANGUAGE", "")
    if env_lang and env_lang.lower() != "system":
        return _normalize_lang(env_lang)

    # 2. Settings.json Flow Launcher
    settings_path = os.path.join(
        os.environ.get("APPDATA", ""),
        "FlowLauncher", "Settings", "Settings.json"
    )
    if os.path.exists(settings_path):
        try:
            with open(settings_path, "r", encoding="utf-8") as f:
                settings = json.load(f)
            lang = settings.get("Language", "")
            if lang and lang.lower() != "system":
                return _normalize_lang(lang)
        except Exception:
            pass

    # 3. Язык интерфейса Windows через WinAPI (мгновенно, без запуска PowerShell)
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        if lang_id & 0x3FF == 0x19:  # LANG_RUSSIAN
            return "ru"
    except Exception:
        pass

    return "en"


def _normalize_lang(lang: str) -> str:
    """Приводит любой тег языка к 'ru' или 'en'."""
    lang = lang.lower().strip()
    # Flow Launcher хранит как 'ru-RU', 'en-US', иногда просто 'ru'
    if lang.startswith("ru"):
        return "ru"
    return "en"


def t(key: str, lang: str, **kwargs) -> str:
    """Возвращает переведённую строку с подстановкой переменных."""
    template = STRINGS.get(lang, STRINGS["en"]).get(key, key)
    return template.format(**kwargs) if kwargs else template


# === WinAPI: DPAPI и буфер обмена ===

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32   = ctypes.WinDLL("user32", use_last_error=True)
crypt32  = ctypes.WinDLL("crypt32", use_last_error=True)


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


kernel32.LocalFree.argtypes     = [wintypes.HLOCAL]
kernel32.GlobalLock.argtypes    = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype     = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes  = [wintypes.HGLOBAL]
user32.OpenClipboard.argtypes   = [wintypes.HWND]
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE

CRYPTPROTECT_UI_FORBIDDEN = 0x1
CF_UNICODETEXT = 13


def _dpapi(func, data: bytes) -> bytes:
    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    if not func(ctypes.byref(blob_in), None, None, None, None,
                CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))


def encrypt_token(token: str) -> str:
    """Шифрует токен ключом текущего пользователя Windows (DPAPI)."""
    return base64.b64encode(_dpapi(crypt32.CryptProtectData, token.encode("utf-8"))).decode("ascii")


def decrypt_token(data: str) -> str:
    return _dpapi(crypt32.CryptUnprotectData, base64.b64decode(data)).decode("utf-8")


def read_clipboard() -> str:
    if not user32.OpenClipboard(None):
        return ""
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    except Exception:
        return ""
    finally:
        user32.CloseClipboard()


# =====================

def load_config() -> dict:
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_config(data: dict):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_token() -> str:
    config = load_config()

    # Миграция: токен открытым текстом из старой версии плагина → шифруем
    if config.get("token"):
        token = config.pop("token")
        config["token_enc"] = encrypt_token(token)
        save_config(config)
        return token

    if config.get("token_enc"):
        try:
            return decrypt_token(config["token_enc"])
        except Exception:
            # Файл скопирован с другого компьютера/пользователя — расшифровать нельзя
            return ""
    return ""


def check_token(token: str) -> str:
    """'ok' | 'invalid' | 'unknown' (нет сети и т.п.)."""
    try:
        from yandex_music import Client
        from yandex_music.exceptions import UnauthorizedError
    except Exception:
        return "unknown"
    try:
        Client(token).init()
        return "ok"
    except UnauthorizedError:
        return "invalid"
    except Exception:
        return "unknown"


def save_token(token: str):
    config = load_config()
    config.pop("token", None)
    config["token_enc"] = encrypt_token(token)
    save_config(config)


def _as_bool(value, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes")
    return default


def _read_plugin_settings_file() -> dict:
    """Настройки, которые Flow сохраняет из окна SettingsTemplate.yaml."""
    try:
        with open(os.path.join(PLUGIN_DIR, "plugin.json"), "r", encoding="utf-8") as f:
            name = json.load(f)["Name"]
        # <FlowData>/Plugins/yad → <FlowData>/Settings/Plugins/<Name>/Settings.json
        path = os.path.join(PLUGIN_DIR, "..", "..", "Settings", "Plugins", name, "Settings.json")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


class Settings:
    def __init__(self, raw: dict):
        download_dir = (raw.get("download_dir") or "").strip() or DEFAULT_DOWNLOAD_DIR
        self.download_dir = os.path.normpath(os.path.expandvars(os.path.expanduser(download_dir)))
        self.quality = QUALITY_OPTIONS.get(raw.get("quality"), "2")
        lyrics = raw.get("lyrics_format")
        self.lyrics_format = lyrics if lyrics in LYRICS_OPTIONS else "none"
        self.skip_existing = _as_bool(raw.get("skip_existing"), True)
        self.open_folder_after = _as_bool(raw.get("open_folder_after"), False)
        self.playlist_folder = _as_bool(raw.get("playlist_folder"), True)
        self.only_music = _as_bool(raw.get("only_music"), False)
        self.stick_to_artist = _as_bool(raw.get("stick_to_artist"), False)


def clean_url(url: str) -> str:
    parsed = urlparse(url)
    # ymd не распознаёт ссылки со слешем в конце (album/123/)
    path = parsed.path.rstrip('/')
    if match := ARTIST_RE.match(path):
        path = match.group(1)
    return urlunparse((parsed.scheme, parsed.netloc, path, '', '', ''))


def is_valid_url(text: str) -> bool:
    try:
        result = urlparse(text)
        return result.scheme in ("http", "https") and result.hostname in YANDEX_MUSIC_HOSTS
    except Exception:
        return False


def is_album_url(url: str) -> bool:
    return "/album/" in url and "/track/" not in url


def detect_type(url: str, lang: str) -> str:
    if "/track/" in url:
        return t("type_track", lang)
    elif "/album/" in url:
        return t("type_album", lang)
    elif "/playlists/" in url or "/playlist/" in url:
        return t("type_playlist", lang)
    elif "/artist/" in url:
        return t("type_artist", lang)
    return t("type_unknown", lang)


def resolve_playlist(url: str, token: str, need_title: bool) -> tuple:
    """
    Возвращает (url, название плейлиста или None).
    Старый формат /users/<логин>/playlists/<номер> переводится в /playlists/<uuid>,
    который понимает ymd. Название запрашивается, только если оно нужно (need_title).
    """
    parsed = urlparse(url)
    old = OLD_PLAYLIST_RE.search(parsed.path)
    new = None if old else NEW_PLAYLIST_RE.search(parsed.path)
    if not old and not (need_title and new):
        return url, None

    from yandex_music import Client
    client = Client(token)

    if old:
        login, kind = old.groups()
        playlist = client.users_playlists(int(kind), login)
        if playlist is None or not playlist.playlist_uuid:
            raise RuntimeError(f"{login}/{kind}")
        url = urlunparse((parsed.scheme, parsed.netloc, f"/playlists/{playlist.playlist_uuid}", '', '', ''))
    else:
        playlist = client.playlist(new.group(1))
        if playlist is None:
            raise RuntimeError(new.group(1))
    return url, playlist.title


def safe_folder_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name[:100] or "playlist"


def acquire_lock(url: str):
    """
    Блокировка от двойного запуска одной и той же загрузки.
    Возвращает открытый файл (держать до конца загрузки) или None, если ссылка уже качается.
    Windows снимает блокировку сама, даже если процесс упадёт.
    """
    name = "yad-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16] + ".lock"
    f = open(os.path.join(tempfile.gettempdir(), name), "a+")
    try:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        return f
    except OSError:
        f.close()
        return None


# Нативное уведомление Windows; если WinRT недоступен — старый balloon tip.
# Все данные передаются через переменные окружения, чтобы ничего не экранировать в скрипте.
NOTIFY_PS_SCRIPT = r"""
try {
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null
    $doc = New-Object Windows.Data.Xml.Dom.XmlDocument
    $doc.LoadXml($env:YAD_TOAST_XML)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($doc)
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:YAD_TOAST_APP).Show($toast)
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    $notify = New-Object System.Windows.Forms.NotifyIcon
    $notify.Icon = [System.Drawing.SystemIcons]::Information
    $notify.Visible = $true
    $notify.ShowBalloonTip(4000, $env:YAD_TITLE, $env:YAD_MESSAGE, [System.Windows.Forms.ToolTipIcon]::Info)
    Start-Sleep -Seconds 5
    $notify.Dispose()
}
"""


def notify(title: str, message: str, folder: str = None, lang: str = "en"):
    actions = ""
    if folder:
        actions = (
            "<actions><action activationType=\"protocol\" "
            f"content={quoteattr(t('btn_open_folder', lang))} "
            f"arguments={quoteattr(Path(folder).as_uri())}/></actions>"
        )
    toast_xml = (
        "<toast><visual><binding template=\"ToastGeneric\">"
        f"<text>{xml_escape(title)}</text><text>{xml_escape(message)}</text>"
        f"<image placement=\"appLogoOverride\" src={quoteattr(Path(ICON_PATH).as_uri())}/>"
        f"</binding></visual>{actions}</toast>"
    )
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", NOTIFY_PS_SCRIPT],
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        env={
            **os.environ,
            "YAD_TOAST_XML": toast_xml,
            "YAD_TOAST_APP": TOAST_APP_ID,
            "YAD_TITLE": title,
            "YAD_MESSAGE": message,
        },
    )


def download_stats(stdout: str) -> tuple:
    """(скачано, недоступно, всего или None) по выводу ymd."""
    done = unavailable = 0
    total = None
    for line in stdout.splitlines():
        if match := YMD_PROGRESS_RE.match(line):
            total = int(match.group(2))
        if YMD_DOWNLOADING_RE.search(line):
            done += 1
        elif YMD_UNAVAILABLE_RE.search(line):
            unavailable += 1
    return done, unavailable, total


def format_stats(stdout: str, is_artist: bool, lang: str) -> str:
    done, unavailable, total = download_stats(stdout)
    if done == 0 and unavailable == 0:
        return t("notif_nothing_new", lang)
    parts = [t("notif_stats", lang, done=done)]
    # Для артиста ymd знает общее число треков лишь приблизительно — пропуски не считаем
    if total and not is_artist:
        skipped = total - done - unavailable
        if skipped > 0:
            parts.append(t("notif_stats_skip", lang, skipped=skipped))
    if unavailable:
        parts.append(t("notif_stats_unavail", lang, unavailable=unavailable))
    return ", ".join(parts)


def last_line(text: str) -> str:
    lines = text.strip().splitlines()
    return lines[-1] if lines else ""


def run_download(url: str, media_type: str, token: str, lang: str, settings: Settings,
                 playlist_title: str = None):
    if playlist_title:
        # Плейлист целиком в своей папке, без раскладки по артистам/альбомам
        target_dir = os.path.join(settings.download_dir, safe_folder_name(playlist_title))
        path_pattern = "#track-artist - #title"
    else:
        target_dir = settings.download_dir
        path_pattern = "#album-artist/#album/#number - #title" if is_album_url(url) else "#album-artist/#album/#title"

    cmd = [
        sys.executable,
        "-c", YMD_LAUNCHER,
        "--quality", settings.quality,
        "--cover-resolution", COVER_RESOLUTION,
        "--path-pattern", path_pattern,
        "--embed-cover",
        "--lyrics-format", settings.lyrics_format,
        "--dir", target_dir,
        "-u", url,
    ]
    if settings.skip_existing:
        cmd.append("--skip-existing")
    if settings.only_music:
        cmd.append("--only-music")
    if settings.stick_to_artist:
        cmd.append("--stick-to-artist")

    try:
        result = subprocess.run(
            cmd,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={
                **os.environ,
                "PYTHONPATH": LIB_PATH,
                "PYTHONIOENCODING": "utf-8",
                "PYTHONUTF8": "1",
                "YMD_TOKEN": token,
            },
        )

        if result.returncode == 0:
            stats = format_stats(result.stdout, "/artist/" in url, lang)
            notify("✅ " + t("notif_done", lang, type=media_type.capitalize()), stats,
                   folder=target_dir, lang=lang)
            if settings.open_folder_after:
                os.startfile(target_dir)
        else:
            # ymd пишет часть ошибок через print() в stdout, а не в stderr
            error = last_line(result.stderr) or last_line(result.stdout) or "Unknown error"
            notify("❌ Yandex Music", t("notif_error", lang, error=error[:200]))

    except Exception as e:
        notify("❌ Yandex Music", t("notif_launch_error", lang, error=str(e)[:200]))


class YandexMusicDownloader(FlowLauncher):

    def _settings(self) -> Settings:
        # Flow кладёт настройки плагина в JSON-RPC запрос; если нет — читаем файл
        raw = self.rpc_request.get("settings") or self.rpc_request.get("Settings")
        if not isinstance(raw, dict) or not raw:
            raw = _read_plugin_settings_file()
        return Settings(raw)

    def _download_result(self, url: str, lang: str, settings: Settings, title_key: str) -> dict:
        media_type = detect_type(url, lang)
        return {
            "Title":       t(title_key, lang, type=media_type),
            "SubTitle":    t("download_sub", lang, url=url, dir=settings.download_dir),
            "IcoPath":     "icon.png",
            "score":       100,
            "ContextData": url,
            "JsonRPCAction": {
                "method":             "download",
                "parameters":         [url],
                "dontHideAfterAction": False,
            },
        }

    def _open_folder_result(self, lang: str, settings: Settings) -> dict:
        return {
            "Title":    t("open_folder", lang),
            "SubTitle": settings.download_dir,
            "IcoPath":  "icon.png",
            "score":    0,
            "JsonRPCAction": {
                "method":             "open_folder",
                "parameters":         [],
                "dontHideAfterAction": False,
            },
        }

    def query(self, query: str):
        query = query.strip()
        token = load_token()
        lang  = get_flow_language()

        # — Нет токена —
        if not token:
            if query.startswith("y0_"):
                return [
                    {
                        "Title":    t("save_token_title", lang, token=query[:6]),
                        "SubTitle": t("save_token_sub", lang),
                        "IcoPath":  "icon.png",
                        "score":    100,
                        "JsonRPCAction": {
                            "method":             "save_token",
                            "parameters":         [query],
                            "dontHideAfterAction": False,
                        },
                    }
                ]
            return [
                {
                    "Title":    t("enter_token", lang),
                    "SubTitle": t("enter_token_sub", lang),
                    "IcoPath":  "icon.png",
                    "score":    0,
                }
            ]

        # — Сброс токена —
        if query == "reset token":
            return [
                {
                    "Title":    t("reset_token_title", lang),
                    "SubTitle": t("reset_token_sub", lang),
                    "IcoPath":  "icon.png",
                    "score":    100,
                    "JsonRPCAction": {
                        "method":             "reset_token",
                        "parameters":         [],
                        "dontHideAfterAction": False,
                    },
                }
            ]

        settings = self._settings()

        # — Пустой запрос: предлагаем ссылку из буфера обмена —
        if not query:
            results = []
            clipboard = read_clipboard().strip()
            if is_valid_url(clipboard):
                results.append(self._download_result(clean_url(clipboard), lang, settings, "clipboard_title"))
            else:
                results.append({
                    "Title":    t("paste_link", lang),
                    "SubTitle": t("paste_link_sub", lang),
                    "IcoPath":  "icon.png",
                    "score":    50,
                })
            results.append(self._open_folder_result(lang, settings))
            return results

        # — Некорректная ссылка —
        if not is_valid_url(query):
            return [
                {
                    "Title":    t("bad_url", lang),
                    "SubTitle": t("bad_url_sub", lang),
                    "IcoPath":  "icon.png",
                    "score":    0,
                }
            ]

        # — Всё ок, показываем кнопку скачивания —
        return [self._download_result(clean_url(query), lang, settings, "download_title")]

    def context_menu(self, data):
        lang = get_flow_language()
        settings = self._settings()
        results = [self._open_folder_result(lang, settings)]
        if isinstance(data, str) and is_valid_url(data):
            results.append({
                "Title":    t("open_in_browser", lang),
                "SubTitle": data,
                "IcoPath":  "icon.png",
                "JsonRPCAction": {
                    "method":             "open_url",
                    "parameters":         [data],
                    "dontHideAfterAction": False,
                },
            })
        return results

    def save_token(self, token: str):
        lang = get_flow_language()
        status = check_token(token)
        if status == "invalid":
            notify("❌ Yandex Music", t("notif_token_invalid", lang))
            return
        save_token(token)
        if status == "ok":
            notify("✅ Yandex Music", t("notif_token_saved", lang))
        else:
            notify("⚠️ Yandex Music", t("notif_token_unchecked", lang))

    def reset_token(self):
        lang = get_flow_language()
        config = load_config()
        config.pop("token", None)
        config.pop("token_enc", None)
        save_config(config)
        notify("🔄 Yandex Music", t("notif_token_reset", lang))

    def open_folder(self):
        settings = self._settings()
        os.makedirs(settings.download_dir, exist_ok=True)
        os.startfile(settings.download_dir)

    def open_url(self, url: str):
        webbrowser.open(url)

    def download(self, url: str):
        lang = get_flow_language()
        token = load_token()

        if not token:
            notify("❌ Yandex Music", t("notif_no_token", lang))
            return

        lock = acquire_lock(url)
        if lock is None:
            notify("⏳ Yandex Music", t("notif_busy", lang))
            return

        try:
            settings = self._settings()
            media_type = detect_type(url, lang)
            os.makedirs(settings.download_dir, exist_ok=True)
            notify("⏳ Yandex Music", t("notif_downloading", lang, type=media_type))

            try:
                url, playlist_title = resolve_playlist(url, token, settings.playlist_folder)
            except Exception as e:
                notify("❌ Yandex Music", t("notif_playlist_err", lang, error=str(e)[:200]))
                return

            # Flow запускает новый процесс на каждое действие, поэтому качаем синхронно:
            # процесс плагина живёт, пока не закончится загрузка
            run_download(url, media_type, token, lang, settings, playlist_title)
        finally:
            lock.close()
            try:
                os.remove(lock.name)
            except OSError:
                pass


if __name__ == "__main__":
    YandexMusicDownloader()
