# Changelog

Все заметные изменения в **Orph Clean** документируются в этом файле.

## [1.0.0] — 2026-12-04

### Первый публичный релиз
- macOS-интерфейс на Edge WebView2 (светлая/тёмная/системная тема с синхронизацией DWM-заголовка Windows 11, 5 акцентных цветов, полоса распределения хранилища, инспектор в стиле Finder, быстрый поиск по игре) + резервный Tkinter UI (`--tk`).
- Сканирование библиотек Steam (`common`, `shadercache`, `compatdata`, `workshop`, `downloading/temp`, кэш клиента, `userdata`), двухуровневый поиск в профиле Windows и `ProgramData`, кэш видеодрайверов NVIDIA/AMD/Intel/D3D.
- Безопасное удаление в Корзину Windows через COM **`IFileOperation`** (`FOFX_RECYCLEONDELETE | FOFX_ADDUNDORECORD`) с поддержкой длинных путей (`>260` символов) и защитой `PreDeleteItem` от тихого безвозвратного удаления.
- Оффлайн-парсер бинарного `appcache/appinfo.vdf` (v27 / v28 / v29) с кэшированием по `(mtime_ns, size)`.
- Фильтр **«Только Steam-дампы»** в `CrashDumps` на основе разбора `MDMP` `ModuleListStream` (`--steam-dumps-only`).
- Режим просмотра **«По играм»** с раскрывающимися карточками, трёхпозиционными чекбоксами и отдельной секцией системных данных.
- Поддержка других лаунчеров (**Epic Games**, **EA App / Origin**, **Ubisoft Connect**, **GOG Galaxy**) и античитов (**BattlEye**, **EasyAntiCheat / EOS**, **EA AntiCheat**).
- Автоматические `.reg`-бэкапы перед удалением ключей реестра, режим симуляции (**Dry-Run**), исключения, экспорт JSON/TXT, история операций и CLI.
- Портативная сборка `--onedir` (`OrphClean.exe`) и GitHub Actions (CI + Release).
