# Русская версия Zettai Zetsumei Toshi 2

Отдельная сборка с японского оригинала. EN-карточки — вспомогательный
справочный источник; русский перевод, размещение, шрифт и игровые проверки
ведутся независимо. Сохранённый каталог JP/EN — снимок источников,
не разрешение менять английские цели.

## Документация и материалы

| Материал | Путь |
| --- | --- |
| Текущая сборка, ограничения и продолжение | [current-state.md](current-state.md) |
| Рабочий журнал | [progress.md](progress.md) |
| Прежние состояния, этапы и описание малой пробы | [history-2026-11-29.md](history-2026-11-29.md) |
| Русская графика: отложенные задачи | [graphics-backlog.md](graphics-backlog.md) |
| Scope текста и словарь | [chapter1.md](chapter1.md), `translation/ru/` |
| Первичный анализ шрифта | [fonts.md](fonts.md) |
| Контуры, интервалы и загрузчик | [research/cyrillic-font.md](research/cyrillic-font.md), [research/font-runtime-probe.md](research/font-runtime-probe.md) |
| Текстовый банк и предметы | [research/chapter1-text-bank.md](research/chapter1-text-bank.md) |
| Сетка и игровой выбор | [research/dialogue-grid.md](research/dialogue-grid.md), [research/live-choice-layout.md](research/live-choice-layout.md) |
| Два ряда и усиление FONTALL | [research/subtitle-fit-and-weight.md](research/subtitle-fit-and-weight.md) |
| Временные английские кнопки | [research/temporary-english-menu-buttons.md](research/temporary-english-menu-buttons.md) |
| Инструменты / тесты / входные ресурсы | `scripts/ru/`, `tests/ru/`, `assets/ru/` |
| Перегенерируемые отчёты / игровые файлы | `analysis/ru/`, `build/ru/` |

## Текущая проба и команды

На 29.11.2026: 1924 поля / 65 held, resident CP932-банк, динамические
имена, кириллица и временные английские кнопки. Полные SHA и раздельные
файловые/игровые результаты — в карточке состояния. Это частичный пакет,
не вся первая глава; русскому тексту ещё нужна независимая рецензия.

Из корня проекта:

```powershell
python -X utf8 scripts/ru/prepare_russian_chapter1.py check
python -m unittest discover -s tests/ru
python -X utf8 scripts/ru/build_chapter1.py --preflight
```

Сборка заменяет предыдущий RU ISO:

```powershell
python -X utf8 scripts/ru/build_chapter1.py
```

Текущие результаты хранятся прямо в `build/`:

- `ZZT2_JP_Russian_Probe.iso`;
- `ru_build_report.json`;
- `ru_build_spec.json`.

`--preflight` не записывает ISO; кандидат и рабочие отчёты могут обновляться.
Проверка перевода `check` использует сохранённый каталог; повторно запускать
первичную подготовку поверх ручных целей не нужно. Общие/EN-тесты запускаются
отдельно: `python -m unittest discover -s tests`.

Исследовательские команды шрифта:

```powershell
python -X utf8 scripts/ru/build_cyrillic_font.py
python -X utf8 scripts/ru/verify_cyrillic_font.py
python -X utf8 scripts/ru/check_cyrillic_font.py
python -X utf8 scripts/ru/inspect_msmincho.py
python -X utf8 scripts/ru/audit_cyrillic_loader.py
```

Источник шрифта — `assets/ru/fonts/MSMINCHO.TTF`; параметры и происхождение
зафиксированы в исследовании. Образцы и файловые проверки не заменяют игру.

## Изоляция и исторические инструменты

Общие оригиналы в `extracted/` неизменны. RU использует общие декодеры,
но пишет только в свои исходники и рабочие игровые файлы. EN ISO,
`build/build_report.json`, `build/build_spec.json`, английские
`build/overlays/` и `build/executables/` русская сборка не заменяет.
Основой служит оригинальный JP ISO, не модифицированный английский образ.

Старый `scripts/ru/build_font_probe.py` оставлен для повторения малой пробы.
Он использует те же RU-имена результатов и заменит текущую расширенную
сборку при запуске; для обычного продолжения использовать `build_chapter1.py`.
Точные старые результаты, подтверждения пользователя и команды сохранены
в архиве и тематических исследованиях. Проверки EN не засчитывать за RU.
