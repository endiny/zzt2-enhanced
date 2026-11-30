# Независимая проверка root codec / pause / WARM / Eating

Финальная узкая перепроверка: `final_recheck.json` — PASS. DELзакрыт,
fullwidth allowlist сужен до11букв,10ожидаемыхPOправок подтверждены.
Прочитаны10изменённыхCP932targets+указатели из фактического ISO9510;
bank352984. Whole-ISO SHA/full9510readback выполняет root отдельно.
Ниже сохранён предыдущий этап проверки и история уже закрытого DELfinding.

29.11.2026. Рецензент не автор проверяемых root-правок. Запись только в
данном review-каталоге; PO, scripts, профили, assets, build/ISO/RU не менялись.
Собственное прежнее `en-button-glyphs-native` исследование рецензента
**не засчитывается независимым одобрением самого себя**. Здесь проверены
новая root реализация, исходные JP/US asset bytes, текущие PO и компоновка.

## Вывод

Текущие payloads исправлений проходят независимую файловую проверку:
9510entries, bank353064. WARM меняет ровно2атласа и2байта ширины ELF;
все соседние archive members, headers, bank, overlays и прочие patches
сохранены. Шесть текстовых правок соответствуют JP. Реальная игра,
активный renderer state/тайминг и кадры не проверены; MAP label проверяется
другим участником и этой квитанцией не одобряется.

Есть один не блокирующий текущие данные дефект codec validation:
`encode_text(chr(127))` возвращаетDEL вместо отказа. Текущие PO DEL не
содержат, но прямой compile_current вызывает load, а не validate, поэтому
добавленный в будущемDEL может пройти codec. Координатору передано
предложение явно запрещать127 и добавить negative test. Статус live-кода
и SHA проверенных файлов сохранены в `evidence.json`; при исправлении
нужна узкая повторная проверка этой ветки.

## Codec и интеграция

`scripts/en_text_codec.py` разрешает ASCII, шесть исходных кнопок/стрелок
`○×△□←→`, fullwidth A–Z. ◎/произвольныйJP/другиеUnicode отклоняются.
Банк, pointer patcher, итоговая файловая проверка и ISO readback используют
один `encode_text`, а не смешивают ASCII-адреса с CP932-длинами. NUL и
control<32, кромеLF, запрещены. Отдельная count-проверка en_catalog
запрещает больше разрешённых glyph, чем присутствует в оригинальном JP
данной единицы; таким образом fullwidth pause не превращается в blanket
fullwidth разрешение для всей игры.

`playtest_layout.glyph_steps` оценивает разрешённые пары полным шагом
`max(step,quad)`, ASCII — по прежним native/scaled метрикам. Это
консервативная модель, а не доказанный actual font-window. Сохранены
явный experimental opt-in и `layout_unverified`; mixed поддержка не
повышает layout в runtime-pass.

## Три подписи паузы

Сверены current PO и исходный JP для records0x2DA880/0x2DA8A0/0x2DA8C0:
`ＰＡＵＳＥ` / `ＣＯＮＴＩＮＵＥ` / `ＥＸＩＴ` возвращены **байт-в-байт
как исходные fullwidth английские labels**, без изменения слов. Это
устраняет внесённую переводом ASCII halfwidth форму; прочий текст не
переведён в fullwidth. В evidence сохранены исходныйUS/currentEN/
скомпилированные строки/CP932 bytes. Игровая геометрия этой проверкой
не подтверждается.

## Три Eating сообщения

JP отдельно задаёт причины отсутствия食材, отсутствия調理器具 и отсутствия
обоих. Текущие EN:

* `Can't eat: no ingredients.`
* `Can't eat: no cookware.`
* `Can't eat: no ingredients` / `or cookware.`

Причины и невозможность食事 сохранены. В третьем `no A or B` означает
отсутствие обоих, как JP; cookware естественно передаёт調理器具. Ни новая
причина, ни лишний предмет/условие не добавлены. Сокращены повторные
`You can't eat because you have...` без потери условий. Полученный target
имеет≤2строк, каждая≤400px по текущей experimental модели. Это ровно
статическая оценка указанной модели, не приёмка всех окон еды в игре.

Сравнение всех9596current msgstr с сохранённым до runtime-fixes scope
обнаружило **ровно6изменений**: эти3Eating и3pause. Других текстовых правок
в проверенном срезе не было; будущая отдельная MAP правка этим не запрещается
и требует своей проверки.

## WARM graphics и UV

Независимо восстановлены JP/US WARM.DAT и все9members. Кандидат заменяет
image+palette payloads только `TEX/12506.TM2` и `TEX/12507.TM2` на точные
US bytes. Их JP headers/размеры/tails остаются исходными; другие7members
и все байты вне двух payload-spans совпадают с JP. Архив/FAT не переносятся
изUS. Два дополнительных ELF UV изменения — исключительно low byte ширины
102→128 по file offsets3173376 и3173416 (Look Around normal/selected).

Проверены все20подходящих нативныхUVrecords для textureIDs12506/12507:
наборы JP/US совпадают, различаются только эти2LookAroundwidths.
U/V/height/координаты и все остальные записи исходны. Navigationcrop102
исходно одинаков вJP/US. Нормальный и selected-orange donor атласы визуально
просмотрены: Warm up/Eat/Item Menu/Save/Close/Look Around/Navigation
соответствуют исходным японским действиям. Диагностические PNG сохранены
здесь; это проверка атласа, не захват игрового меню.

Generalized helper допускает только группы IMENU/WARM. DonorTBW6 разрешён
только дляWARM, прежние2/4 остаются дляIMENU. Даже допустимый donorTEX0
не копируется вJPheader: заменяются payloads, а permitted differences
проверяются отдельно. Builder дополнительно проверяет исходные SHA иUVold
bytes, отказывает неизвестной warm strategy. На реальном текущемspec
сравнён WARM on/off: bank и overlays совпадают, все прочие asset patches
совпадают, добавляются только2WARMpayloadspans и2UVwidthbytes.

## Проверки и точка продолжения

Независимо выполнены5codec,32catalog/resolver и5inventory-assets tests:
42passed. `check_fixes.py` также проверил текущие9510compiled targets,
все20UVrecords, WARM on/off и6text-fix JP/US/currentPO связей.
Исходные/проверенные SHA и точные результаты — в `evidence.json`.

Следующий шаг root: DELnegativefix, отдельная MAP приёмка, общие требуемые
checks, сборка и ISO readback. Сборка/визуальный плейтест в эту рецензию
не включены. Повторение локального review:

```powershell
python -B -X utf8 translation/reviews/en-runtime-fixes-review/check_fixes.py
```
