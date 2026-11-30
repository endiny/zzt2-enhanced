# Естественность английских реплик: 28.11.2026

После замечаний пользователя о vulnerable woman и take responsibility
прочитаны английские цели 977 MES начального пакета: 950 записей карточек
сцен и 27 записей базовой пробы. Для выбранных кандидатов повторно сверены
JP, US и соседние реакции/варианты. Это редакторский проход текущим агентом,
не независимая полная повторная проверка смысла всех 977 японских строк.
Немаркированные строки проверялись по связи с выбранными MES, а не все подряд.

## Исправления

Изменены ещё 13 MES и три немаркированных варианта; две первоначальные
реплики пользователя в это число не входят. Полный перечень JP/US,
прежний и текущий EN и причины сохранены в ручном источнике
`translation/reviews/naturalness_2026_11_28.json`.

| Прежняя формулировка | Текущая формулировка |
| --- | --- |
| I only did what anyone should do. | I just did what anyone should. |
| It shook all of a sudden, so it couldn't be helped. Don't worry about it. | Everything shook so suddenly. You couldn't help it. Don't worry about it. |
| There's a sense of possibility in everything Governor Tanabe does. | There's real vision behind everything Governor Tanabe does. |
| give my wife and kids a good meal | treat my wife and kids to a good meal |
| I should learn from you. | I should follow your example. |
| I don't know which one is the adult. | It's hard to tell who's the grown-up here. |
| She'd resent me if I did that! | She'd hold it against me if I did that! |
| What? I don't need anything from you! | What? I don't want to talk to you! |

В представлении губернатора MES006–008 устранена висящая конструкция
Now, as mayor... / and now as governor, he has.... Теперь006 называет
Танабэ и его должность при планировании;007 связывает значительные усилия
тогда и сейчас, в должности губернатора;008 приглашает его произнести тост.
Имя переставлено внутри одного связного представления. Новых MES,
дополнительных показов, событий или озвучки не создавалось.

Сохранены неприятные и нарочитые реплики, когда это характер/выбор из JP:
угроза бросить спутницу, грубость о человеке в Care Center, хвастовство.
Естественность не означает смягчение характера или добавление мотивов.

## Неоднозначные случаи

- MES414 M1_01_00: current leak технически передаёт漏電, но звучит сухо.
  До подтверждения объекта в сцене не заменено на electrified water,
  short circuit или описание проводки, отсутствующие в JP.
- M1_01_05 MES319/321/323/389/328/331: stand on you/me может буквально
  соответствовать использованию человека как ступеньки. Give me a boost
  звучит привычнее, но может скрыть этот физический смысл; без проверки
  позы/анимации прежний вариант сохранён.
- M1_01_00 MES520_LOOK и883_EVE: お疲れ様 зависит от того, приветствие это,
  прощание или благодарность за работу. Нужен игровой контекст.

## Проверка и пределы

Повторение:

```powershell
python -X utf8 scripts/chapter1_text.py
python -X utf8 scripts/check_unmarked_text.py
python -X utf8 scripts/compile_chapter1_bank.py
python -X utf8 scripts/build_chapter1.py --preflight
```

977 подготовленных MES, 559 немаркированных записей, 61 разрешённое меню
без пропущенных вариантов; bank2066 без пропусков. Проверены привязки
к оригиналу, управляющие команды и сборка в памяти. ISO не перезаписывался.
JP/US, RU и исходные игровые файлы не менялись. Реальный темп чтения,
синхронизация с голосом и видимые переносы требуют плейтеста после сборки.
