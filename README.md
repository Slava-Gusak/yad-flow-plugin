# YAD — Flow Launcher Plugin

**YAD** (yandex downloader) — плагин для [Flow Launcher](https://www.flowlauncher.com/), позволяющий скачивать треки, альбомы и плейлисты с Яндекс Музыки прямо из строки поиска. Все зависимости включены — ничего дополнительно устанавливать не нужно.

Использует утилиту [yandex-music-downloader](https://github.com/llistochek/yandex-music-downloader) от [llistochek](https://github.com/llistochek).

---

**YAD** sounds like the Russian word for "poison" (яд), just kept it for fun) — a [Flow Launcher](https://www.flowlauncher.com/) plugin for downloading tracks, albums and playlists from Yandex Music directly from the search bar. All dependencies are bundled — no extra installation needed.

Built on top of [yandex-music-downloader](https://github.com/llistochek/yandex-music-downloader) by [llistochek](https://github.com/llistochek).

## Возможности / Features

- Скачивание треков, альбомов, плейлистов и всей дискографии артиста
- Качество до FLAC (при наличии подписки Яндекс Плюс)
- Обложка в оригинальном разрешении, встроенная в файл; тексты песен (обычные или LRC)
- Автоматическая сортировка по папкам: `Артист / Альбом / Трек`, плейлисты — в отдельную папку
- Многодисковые альбомы: треки нумеруются как `1.5`, `2.5`
- Уже скачанные треки пропускаются
- Ссылка из буфера обмена — достаточно набрать `yad`
- Уведомления Windows со статистикой загрузки и кнопкой «Открыть папку»
- Окно настроек в Flow Launcher
- Токен проверяется при вводе и хранится в зашифрованном виде (Windows DPAPI)
- Интерфейс на русском и английском языках

---

- Download tracks, albums, playlists and full artist discography
- Quality up to FLAC (requires Yandex Plus subscription)
- Original resolution cover art embedded in the file; lyrics (plain text or LRC)
- Automatic folder sorting: `Artist / Album / Track`, playlists go to their own folder
- Multi-disc albums: tracks are numbered `1.5`, `2.5`
- Already downloaded tracks are skipped
- Link from the clipboard — just type `yad`
- Windows notifications with download stats and an "Open folder" button
- Settings window in Flow Launcher
- Token is verified on entry and stored encrypted (Windows DPAPI)
- Russian and English interface

---

## Требования / Requirements

- [Flow Launcher](https://www.flowlauncher.com/)
- [Python 3.10+](https://www.python.org/downloads/)
- Подписка Яндекс Плюс / Yandex Plus subscription

---

## Установка / Installation

1. Скачай `yad.zip` из последнего релиза / Download `yad.zip` from the latest release
2. Распакуй его в папку / Extract it to:
```
%APPDATA%\FlowLauncher\Plugins\yad\
```
3. Перезапусти Flow Launcher / Restart Flow Launcher

---

## Настройка токена / Token setup

Нужен OAuth-токен Яндекс Музыки — он начинается с `y0_`. Способы получения описаны здесь: [ym.marshal.dev/token](https://ym.marshal.dev/token/#implicit-oauth).

You need a Yandex Music OAuth token — it starts with `y0_`. See how to get one: [ym.marshal.dev/token](https://ym.marshal.dev/token/#implicit-oauth).

```
yad y0_ВАШ_ТОКЕН
```

Плагин проверит токен и сохранит его в `config.json` в зашифрованном виде. Расшифровать его можно только под тем же пользователем Windows — на другом компьютере токен нужно ввести заново.

The plugin verifies the token and saves it encrypted in `config.json`. It can only be decrypted by the same Windows user — enter the token again on another PC.

---

## Использование / Usage

| Команда / Command | Действие / Action |
|---|---|
| `yad` | Скачать ссылку из буфера обмена или подсказка / Download link from clipboard, or hint |
| `yad [ссылка]` | Скачать трек / альбом / плейлист / артиста |
| `yad reset token` | Сбросить токен / Reset token |

В контекстном меню результата (`Shift+Enter`) — «Открыть папку загрузок» и «Открыть в браузере».

The result's context menu (`Shift+Enter`) has "Open downloads folder" and "Open in browser".

Поддерживаются ссылки с UTM-метками, вкладки артиста (`/artist/123/albums`), старые (`/users/<логин>/playlists/3`) и новые ссылки на плейлисты, домены `music.yandex.ru / .com / .by / .kz / .uz`.

Supported: links with UTM parameters, artist tabs, old and new playlist links, and all regional Yandex Music domains.

---

## Настройки / Settings

Flow Launcher → Настройки → Плагины → Yandex Music Downloader:

| Параметр / Setting | По умолчанию / Default |
|---|---|
| Папка загрузки / Download folder | `%USERPROFILE%\Music\YandexMusic` |
| Качество / Quality | FLAC |
| Тексты песен / Lyrics | none |
| Пропускать скачанные / Skip existing | ✅ |
| Открывать папку после загрузки / Open folder after download | ❌ |
| Плейлист в отдельную папку / Playlist into its own folder | ✅ |
| Артист: только музыка / Artist: music only | ❌ |
| Артист: только его альбомы / Artist: own albums only | ❌ |

---

## Куда сохраняются файлы / Where files are saved

```
<Папка загрузки>/Артист/Альбом/Номер - Трек
<Папка загрузки>/Название плейлиста/Артист - Трек
```

---

## Сборка lib / Building lib

Все зависимости лежат в `lib` с зафиксированными версиями из `requirements.txt`. Чтобы пересобрать (например, после смены версии Python или для обновления):

All dependencies are bundled in `lib`, pinned in `requirements.txt`. To rebuild (e.g. after changing Python version or to update):

```
python build_lib.py
```
