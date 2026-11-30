# Штатные button/arrows глифы и полноширинные подписи паузы

29.11.2026. Только чтение исходных ресурсов/кода и изолированный MIPS-runner.
PO, codec, общие scripts, профили, build/ISO и RU не менялись. Реальная игра,
кадры GS, актуальное состояние загруженного font-window и тайминг не проверены.

## Кнопки и стрелки

В оригинальных FONTALL и FONT_IMENU подтверждены ненулевые raster и реальные
TBL entries для `○△□×←→↑↓●▲■`. Нужные○/△/□/×/стрелки используют пары CP932:

| Глиф | CP932 | Native glyph index |
|---|---|---:|
| ○ | 819B | 0xEE |
| △ | 81A2 | 0xF2 |
| □ | 81A0 | 0xF0 |
| × | 817E | 0xDC |
| ← | 81A9 | 0xF9 |
| → | 81A8 | 0xF8 |
| ↑ | 81AA | 0xFA |
| ↓ | 81AB | 0xFB |

**◎ отсутствует в обоих шрифтах**: CP932819D, TBL=FFFF. Запуск реальной
функции0x331C00 возвращает fallback▲ (index0xF3), а не рисунок◎.
Его нельзя объявлять поддержанным по одному присутствию в SOURCE_GLYPHS.
Данный отчёт не расширяет policy allowlist: root разрешает только явно
нужные исходные символы. Слово Circle вместо○ не предлагается.

## Двухбайтовый путь

* Grid encoding mode0 выбирает classifier0x193160 через0x192858; этот
  classifier распознаёт CP932 lead ranges81–9F/E0–EF. Mode1 выбирает
  single-byte classifier0x193150 и для mixed CP932 непригоден.
* Scanner0x193918→0x1927C0 определяет1/2байта. Scalar staging path
  0x193BA8 копирует оба байта и одинаковую palette запись, увеличивая
  позицию на2. Это исполнено в изолированном runner для всех23исследованных
  символов (12button candidates+11pause letters), не только прочитано.
* Текущий patched print0x32F100 собирает CP932 pair как lead<<8|trail,
  продвигая source pointer на2. Native0x331C00 преобразует код и читает
  настоящий glyph index из FONTALL/FONT_IMENU.TBL. Все46lookups исполнены.
* В mode0 такие пары получают **полный stepX**, тогда как ASCII идёт
  половинным/метрическим шагом. Пара не должна оцениваться как один
  ASCII halfcell при переносе, byte-grid measurement или оценке buffers.
* `scaled_helper_code` применяет ASCII metric lookup только к32..126;
  CP932 pair туда не попадает. После helper native advance пары сохраняется.

Шесть смешанных прогонов `A + present symbols + B` используют реальные
patched instructions и реальную native glyph queue: FONTALL/FONT_IMENU ×
quad/step20,22,24. Все коды дошли как цельные пары, все glyph indices верны,
после каждого CP932 glyph position выросла на полный step. Это инструкциям
соответствует, но runtime font/окна конкретной сцены не подтверждает.

Риски для mixed codec: все `.encode('ascii')`, длины/буферы/адреса,
wrap/truncation, anchors/native autowidth и ISO readback должны использовать
одну общую политику CP932 для узкого allowlist. Byte slicing, grid row edge
или color-fragment boundary не должны разделить пару. Изолированные тесты
не доказывают, что arbitrary command/layout не разрежет её при реальном
показе. Нельзя разрешать произвольный JP/Unicode на основании этих символов.

## Три подписи паузы

Оригинальные ELF file records0x2DA880/0x2DA8A0/0x2DA8C0 содержат
`ＰＡＵＳＥ`, `ＣＯＮＴＩＮＵＥ`, `ＥＸＩＴ` — уже английский текст,
набранный fullwidth Latin. Это **11**, а не12уникальных букв:
`ＡＣＥＩＮＯＰＳＴＵＸ`. Для каждой проверен ненулевой raster, оба TBL,
actual native lookup и тот же mixed print/grid pair путь. Точные исходные
record bytes/pointers/CP932 строки сохранены в evidence.

Замена на ASCII меняет продвижение на halfwidth/metric; возвращение именно
этих трёх исходных fullwidth labels восстанавливает fullstep при mode0.
Это не повод превращать весь перевод в fullwidth. Ресурсная проверка
касается11использованных букв; allowlist A–Z при source-origin — отдельное
узкое правило root, не заявление о проверке всего алфавита этим отчётом.

Для CONTINUE/EXIT найдены реальные consumer arrays VA0x3A7F30/0x3A7F50.
Callers0x18270C/0x1822FC передают их в0x183D80; тот выбирает font-window5
и передаёт record+4 в0x32F100. Это **не** меню0x1D3190 с прежним native
byte-autowidth. В0x183EB8 соседняя description-centering ветка использует
strlen×10; её нельзя автоматически приписать всем трём labels.
Полная геометрия заголовка/рамки паузы здесь не утверждается. Подмена
fullwidth→ASCII как причина более узких надписей подтверждается по самим
исходникам и шагам печати; результат исправления нужно увидеть в игре.

## Повторение и квитанция

`python -X utf8 translation/reviews/en-button-glyphs-native/audit_native_glyphs.py`

Выход `evidence.json`: SHA исходного ELF/DAT/TBL и patch-source,
TBL offsets/indices/raster hashes/ink bounds, exact instruction guards,
46native lookups,23grid pair-copy runs и6mixed-print runs. Все изменения
памяти в тестах существуют только внутри изолированного Python Machine.
