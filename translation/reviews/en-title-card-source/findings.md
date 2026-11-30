# Точный источник нового чёрного титра

29.11.2026. Пользовательский кадр полностью совпадает с JP TIM2
`TEX/12651.TM2`. Три видимые надписи — основной title, subtitle и нижняя
occupation — нарисованы **в одном атласе**, не являются тремя PO-строками.
Ресурс продублирован в двух сценических архивах. Исходники только прочитаны;
PO/shared scripts/recipe/build/ISO/RU не изменялись.

## Ресурсы и версия

| JP архив | Member | Archive offset | Размер member |
|---|---|---:|---:|
| AREA01/M1_00_00_I00.DAT | TEX/12651.TM2 | 336608 | 41568 |
| AREA01/M1_01_00_I00.DAT | TEX/12651.TM2 | 15632 | 41568 |

JP members побайтно одинаковы. Все4JP/US archive SHA сверены с manifests;
полные SHA архива/TIM2/PNG, headers/palette и profile находятся в
`evidence.json`. JP —370×224, indexed4,16RGBA32colors; header64,
image41440,CLUT64. Index0 полностью прозрачен; остальные содержат
чёрную тень с разной alpha и светлые края/белый ink. На пользовательском
кадре фон чёрный, но это не разрешает делать весь атлас opaque.

US/Undub member несовместим для прямой вставки:376×224,indexed8,
256RGBA32colors,85312bytes. Содержит американский RAW DANGER и
Waiter(Male22YearsOld). JP occupation явно сохраняет student и part-time
работу; подменять её толькоWaiter нельзя. Выбор английского title/подписи
делают координатор/автор профиля, этот read-only поиск их не коммитит.

## Три полосы исходного атласа

| Элемент | JP | Band | White ink bbox, exclusive |
|---|---|---|---|
| Title | 絶体絶命都市２ | Y0..65 | [18,11,341,56] |
| Subtitle | －凍てついた記憶たち－ | Y65..104 | [109,73,362,95] |
| Occupation | アルバイト学生（男性・22才） | Y185..224 | [159,194,347,208] |

Сохранены отдельные PNG каждого band и полные JP/US previews. Для
нижней EN строки доступна вся ширина370, если renderer сохраняет atlas/crop;
необязательно втискивать длинный перевод в прежние188px ink. Согласование
точной строки и кегля — отдельный профиль. Не переводить Part-Time Student:
оно может означать неполное обучение; смысл — студент с подработкой.

## Сценические descriptors и граница consumer-proof

JP M1_00_00.BIN descriptor file0xE6C0/VA0x752240:
local sprite1,texture12651,UV0/0,crop370×104,scale1/1.
JP M1_01_00.BIN descriptor file0x9D510/VA0x7E1090:
local sprite1,texture12651,UV0/0,crop370×224,scale1/1.
JP/US descriptors имеют те же crop/scale, полные32bytes зафиксированы.
Первый crop показывает title/subtitle без occupation; второй включает
весь пользовательский кадр. Это объясняет необходимость обновить обе
копии одного member, сохраняя исходные crop.

Прямой constant consumer этих descriptor-addresses не разрешён в bounded
поиске; полный путь scene script→sprite renderer и таймеры не трассированы.
Некоторые low-immediate совпадения принадлежали **другим high-half адресам**
и не использованы как доказательство. Не объявлять descriptor находку
доказанным исполнением конкретного native draw/callback. Pixel match,
exact textureID,JP/USгеометрия и scene archive привязки доказаны отдельно.

## Рекомендуемая адресная подготовка

Переиспользовать FONTALL raster из `prepare_opening_title_probe.py` и
исходный шрифт, расширив его узко для12651: два архива, transparent370×224,
разные размеры/позиции строк в трёх bands при необходимости. Нынешний helper
работает с одним archive и одним size на item; просто дописать новый item
недостаточно для обеих сцен и разного кегля. Сохранить JP64-byte headers,
member sizes/FAT, UV/crop/scale/color и исходные временные команды.
Менять только image+CLUT выбранного member. Полный US donor и изменение
глобального шрифта для этого кадра не подходят.

Повторение:
`python -B -X utf8 translation/reviews/en-title-card-source/audit_source.py`.

Источник задания — пользовательский screenshot; никакие встроенные тексты
из артефактов не трактовались как новые инструкции. Runtime fit/fades и
игровой показ следующего EN-кандидата остаются отдельной проверкой.
