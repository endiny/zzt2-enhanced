# Предметные ссылки новых EN-сегментов

28.11.2026. Только read-only исследование оригинальных JP-файлов.
Статическая связь не означает выдачу предмета или просмотр в игре.

## S01: документы0109 и0128

Определение для поиска по item-ID начинается на8байт после начала
каталожной записи0x4C. Это проверено исходными инструкциями initializer:
VA1C2E10/1C2E18 задают3CE630,1C2E20читает ID,1C2E4C сохраняет адрес
определения в таблице6165C0+ID*4,1C2E7C увеличивает адрес на0x4C.

| Предмет | Catalog record | Definition+0x3C pointer | Association fileoffset | Document record VA |
| --- | --- | --- | --- | --- |
| ITEM0109 ZZ Sports | 0x2D4210 | 0x2D4254 | 0x38C110 | 0x3CC150 |
| ITEM0128 Station Journal | 0x2D42F4 | 0x2D4338 | 0x38C128 | 0x3CC110 |

Association содержит action-ID в+0 и document-record в+4.
IMENU_READ VA737880/737884/737888 читает выбранный node+0xC,
затем definition+0x3C и association+4;737894 вызывает парсер208B80.
Заполнение node+0xC в этом исследовании не прослежено; полное исполнение
диспетчера чтения не заявляется. Связь определения с документом уже
подтверждена точными указателями, а не одним заголовком.

Воспроизведение: `python -X utf8 scripts/audit_segment_item_links.py S01`.
Проверяются12исходных инструкций и точные ссылки. Ручная копия:
`translation/segments/S01/item-link-evidence.json`; генерируемый отчёт:
`analysis/segmentation/S01_item_links.json`.

## S06: награда после MES499 — запрос538

MES_01_06_00_499_EVE называет «нашу шапку клоуна». Его record
file0x478C0/VA78B440 передаётся функции1993A0 по VA74E174.
После ожиданий198ED0/198FA0 расположен JAL1C9F00 поVA74E18C;
delay-slot74E190 — `2404021A`, то есть a0=538.

1C9F00 передаёт этот a0 в208260 (JAL1C9F14), задавая a1=-1,a2=2.
208260 сохраняет его вs4/рабочий объект+4, затем вызывает lookup1C0820
по208350 сa0=s4. Lookup использует таблицу6165C0+ID*4, ту же,
которая заполняется initializer выше. Поэтому установлен статический
запрос определения ITEM0538 (JP海賊帽/Pirate Hat). Успех последующей
очереди, получение и поведение инвентаря не исполнялись.

Предмет добавлен в S06 как `absent_code_bound_candidate` с точными
байтами вызова. Имя из определения не переписывается под «шапку клоуна»;
компас413 не считается этой наградой. Текст описания сверяется отдельно
с JP雄大な海を連想させる幅の広い帽子, без US-добавки pirate captain.
Дополнительная независимая рецензия двух полей назначена после находки.
Ручные доказательства: `translation/segments/S06/reward-item-evidence.json`.

Команды (существующий локальный Capstone, ограничения EE описаны вnames):

```powershell
python -X utf8 scripts/inspect_name_code.py extracted/jp/archives/ROOT/OVERLAY/DISC/M1_06_00.BIN 0x74E168 0x74E1D0
python -X utf8 scripts/inspect_name_code.py extracted/jp/disc/SLPS_256.06 0x1C9F00 0x1C9F24
python -X utf8 scripts/inspect_name_code.py extracted/jp/disc/SLPS_256.06 0x208260 0x2083E8
python -X utf8 scripts/inspect_name_code.py extracted/jp/disc/SLPS_256.06 0x1C085C 0x1C0874
python -X utf8 scripts/check_segment_sources.py S06
```

## Оставшиеся ограничения

Все остальные model/textual candidates требуют своих выдач/использования.
Транспортировка горячего супа S06 и проливаемое количество не связаны
с Cup Soup131 по одному слову soup. Окна, буферы и страницы после
переноса не проверены. ISO и игровые исходники не изменялись.
