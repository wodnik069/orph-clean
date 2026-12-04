# Orph Clean

[![CI](https://github.com/wodnik069/orph-clean/actions/workflows/ci.yml/badge.svg)](https://github.com/wodnik069/orph-clean/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/wodnik069/orph-clean?style=flat-square&color=5E5CE6)](https://github.com/wodnik069/orph-clean/releases)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0078D6?style=flat-square)](#требования)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#запуск-из-исходников)
[![License: MIT](https://img.shields.io/badge/license-MIT-30D158?style=flat-square)](LICENSE)

Лёгкая и безопасная утилита для Windows в стиле **Apple macOS** (Edge WebView2, светлая/тёмная/системная тема, 5 акцентных цветов, инспектор в стиле Finder, режим группировки **«По играм»**) для поиска и очистки остаточных файлов удалённых игр Steam, кэшей других лаунчеров и хвостов античитов.

---

## Возможности

- **Steam-библиотеки** — автоматический поиск всех библиотек через `libraryfolders.vdf`:
  - `common` (остатки удалённых игр с защитой системных папок `Steamworks Shared`, `Proton` и др.);
  - `shadercache` и `compatdata`;
  - `workshop` (`content`, `downloads`, `temp` и осиротевшие `appworkshop_<appid>.acf`);
  - `downloading` / `temp` (зависшие загрузки и старые временные файлы);
  - кэш клиента Steam (`htmlcache`, `appcache\httpcache`, `dumps`, `logs` — очищается только содержимое, занятые файлы пропускаются);
  - `userdata` (локальные сохранения и скриншоты — **сняты с автовыбора**).
- **Профиль Windows и `ProgramData`** — двухуровневый поиск (`Игра` и `Издатель\Игра`, например `Paradox Interactive\Victoria 3`, `CD Projekt Red\Cyberpunk 2077`) в `Documents`, `My Games`, `Saved Games`, `AppData\Local`, `LocalLow`, `Roaming`, `ProgramData` (снято с автовыбора).
- **Кэш видеодрайвера (GPU)** — `D3DSCache`, `NVIDIA DXCache/GLCache/NV_Cache`, `AMD DxCache/DxcCache/GLCache/VkCache`, `Intel ShaderCache`.
- **Windows `CrashDumps` с фильтром Steam** — чтение заголовка `MDMP` (`ModuleListStream`) определяет исходный `.exe`. Дампы сторонних программ помечаются бейджем **«Не Steam»** и снимаются с автовыбора; есть мгновенный переключатель **«Только Steam-дампы»** и флаг `--steam-dumps-only`.
- **Другие лаунчеры** — кэши (`CEF`, `webcache`, логи, `crashes`), осиротевшие папки игр (проверка манифестов `.item` в Epic), остатки устаревшего Origin и удалённых клиентов **Epic Games**, **EA App**, **Ubisoft Connect** (`savegames` не затрагивается) и **GOG Galaxy**.
- **Античиты** — кэши и per-game службы **BattlEye** (объединяются с играми в режиме «По играм»), **EasyAntiCheat / EOS** (автозащита, если установленная игра Steam использует EAC) и **EA AntiCheat** (всегда сняты с автовыбора).
- **Реестр Windows** — осиротевшие ключи `Uninstall\Steam App <AppID>` с полностью **оффлайн**-определением названий игр по `HKCU\Software\Valve\Steam\Apps`, логам Steam и бинарному парсеру `appcache\appinfo.vdf` (v27 / v28 / v29).
- **Режим «По играм»** — объединяет `common`, `userdata`, `AppData`, `BattlEye` и реестр одной игры в раскрывающуюся карточку с трёхпозиционными чекбоксами и отдельной секцией системных кэшей.
- **Быстрый запуск и отзывчивый UI** — сборка `--onedir` (~300 мс старт), параллельный подсчёт размеров через `os.scandir` и `ThreadPoolExecutor`, предпрогрев сканирования во время инициализации WebView2, делегированные `O(1)`-обновления списка.

---

## Безопасность

- По умолчанию файлы удаляются **в Корзину Windows** через современный COM-интерфейс **`IFileOperation`** (`FOFX_RECYCLEONDELETE | FOFX_ADDUNDORECORD`) с нативной поддержкой путей длиннее 260 символов и защитой `PreDeleteItem` от тихого безвозвратного удаления.
- Перед удалением ключей реестра автоматически создаётся резервная копия **`.reg`** в `%APPDATA%\OrphClean\registry_backups`.
- Объекты `HKLM` и `Program Files` помечаются индикатором прав администратора; доступен перезапуск с повышением прав (UAC) в один клик.
- Режим симуляции (**Dry-Run**), список **исключений**, отмена сканирования/очистки, **экспорт отчёта** (JSON/TXT) и **история операций**.
- Защита от обхода симлинков и **NTFS junctions**, защита системных, корневых каталогов Windows, Steam и `Common Files`.
- Настройки, журнал `cleanup_history.log`, кэш WebView2 и `.reg`-бэкапы хранятся в `%APPDATA%\OrphClean\`.

Подробности модели безопасности см. в [SECURITY.md](SECURITY.md).

---

## Требования

- **Windows 10 / 11 (64-бит)**
- **Microsoft Edge WebView2 Runtime** (предустановлен в Windows 11 и актуальной Windows 10; при запуске из исходников доступен резервный интерфейс Tkinter через `--tk`)
- Для запуска из исходников: **Python 3.10+** (протестировано на Python 3.14)

---

## Установка и запуск

### 1. Портативная сборка (GitHub Releases)
1. Скачайте `OrphClean-v1.0.0-portable-win64.zip` со страницы **[Releases](https://github.com/wodnik069/orph-clean/releases)**.
2. **Полностью распакуйте** архив в любую папку (рядом с `OrphClean.exe` должна лежать папка `_internal`).
3. Запустите `OrphClean.exe`.

> **Примечание:** сборка не имеет коммерческой цифровой подписи, поэтому Windows Defender SmartScreen может показать предупреждение при первом запуске (*«Подробнее» → «Выполнить в любом случае»*). Вы всегда можете проверить код и собрать `.exe` самостоятельно.

### 2. Запуск из исходников
```powershell
git clone https://github.com/wodnik069/orph-clean.git
cd orph-clean
python -m pip install -r requirements.txt
python main.py
```

Резервный Tkinter-интерфейс (если недоступен WebView2):
```powershell
python main.py --tk
```

### 3. Консольный режим (CLI)
```powershell
python main.py --scan
python main.py --scan --game "Cyberpunk 2077"
python main.py --scan --steam-dumps-only
python main.py --scan --no-launchers --no-anticheats
python main.py --clean --dry-run
python main.py --scan --json
python main.py --version
```

---

## Сборка EXE и тестирование

```powershell
# Установка инструментов разработки
python -m pip install -r requirements-dev.txt

# Запуск юнит-тестов (все тесты изолированы в TemporaryDirectory)
python -m unittest discover -s tests -v

# Перегенерация иконки (опционально)
python build_icon.py

# Сборка портативного --onedir приложения -> dist\OrphClean\OrphClean.exe
python -m PyInstaller --noconfirm --clean OrphClean.spec
```

---

## Структура проекта

```text
OrphClean/
├── assets/               # Иконки приложения (.ico / .png)
├── cleaner/
│   ├── cli.py            # CLI-интерфейс
│   ├── gui.py            # Edge WebView2 UI и JS-API мост
│   ├── gui_tk.py         # Резервный Tkinter-интерфейс (--tk)
│   ├── models.py         # Категории, Finding, группировка «По играм»
│   ├── scanner.py        # Сканер Steam, профиля, GPU, CrashDumps, лаунчеров, античитов, реестра
│   ├── settings.py       # Настройки, исключения и парсер истории
│   ├── trash.py          # Удаление через COM IFileOperation, .reg-бэкапы и проверки путей
│   ├── utils.py          # Быстрый scandir, форматирование, Win32-хелперы
│   ├── vdf_parser.py     # Текстовый VDF/ACF и бинарный appinfo.vdf (v27/v28/v29)
│   └── ui/               # HTML / CSS / JS фронтенд (без внешних CDN)
├── tests/                # Изолированные unit-тесты
├── .github/              # GitHub Actions (CI + Release) и шаблоны Issue/PR
├── build_icon.py         # Генератор supersampled squircle-иконки
├── main.py               # Точка входа (ленивые импорты)
├── OrphClean.spec        # Конфигурация PyInstaller (--onedir)
└── pyproject.toml        # Метаданные проекта
```

---

## Дисклеймер

**Orph Clean** — независимый проект с открытым исходным кодом. Он не связан с Valve (Steam), Epic Games, Electronic Arts, Ubisoft, GOG, BattlEye или EasyAntiCheat. Все торговые марки принадлежат их правообладателям.

## Лицензия

Распространяется под лицензией [MIT](LICENSE).
