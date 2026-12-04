## Что изменено
-

## Проверка безопасности
- [ ] Новые/потенциально чувствительные категории сняты с автовыбора (`selected_by_default=False`)
- [ ] Обход файлов не следует за симлинками / NTFS junctions
- [ ] Тесты не трогают реальные пользовательские файлы и реестр

## Тесты
- [ ] `python -m unittest discover -s tests -v`
- [ ] `python -m compileall -q cleaner tests main.py`
