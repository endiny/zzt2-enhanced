# Проверка исходников нескольких EN-оверлеев

28.11.2026. `scripts/check_segment_sources.py` читает реальный manifest
сегмента: `scene_sources`, `unmarked_sources`, `item_source`.
Совокупность карточек должна покрывать все назначенные планом файлы;
каждая отдельная карточка не обязана покрывать весь сегмент.

Файл MES определяется по `file`/`source_file` записи, группы, затем карточки.
MES извлекаются повторно из оригинальных бинарных файлов, а не принимаются
на веру из `analysis/text`. Проверяются полный ID, указатели ID/текста,
метаданные, точные CP932-байты, NUL и SHA оригинала по `manifests/`.
Отсутствующая US-пара допускается с явной причиной; JP остаётся источником.
Состав choices сравнивается с учётом файла и порядка вариантов;
неразрешённые вызовы перечисляются отдельно и не исчезают из отчёта.

Назначенные предметы/документы перечисляются в `required_item_keys` и
`required_document_keys`; отсутствие поля/записи не считается пустым scope.
Предметный каталог повторно извлекается из исходных ELF. Модель проверяется
во всех файлах сегмента; это по-прежнему только ресурсный кандидат.
Общие ELF-реакции можно назначать через `items.inventory_ui` с таким же
форматом привязки, как у документа, и `required_inventory_ui_keys`.

Сохраняются команды PIL/PIF/PL, цвета, страницы и printf, включая порядок.
Символ ○ из JP обязан остаться в цели. Он проходит проверку источника,
но получает явный `encoding_layout` blocker: текущий ASCII bank и метрики
соответствующего окна этим изменением не адаптированы. Остальные новые
не-ASCII глифы по-прежнему требуют адресного решения.

## Воспроизведение файловой проверки

```powershell
python -X utf8 scripts/check_segment_sources.py S01
python -X utf8 scripts/check_segment_sources.py S02
python -X utf8 scripts/check_segment_sources.py S03
python -X utf8 -m unittest discover -s tests -p test_segment_sources.py
python -X utf8 -m unittest discover -s tests -p 'test_*.py' -q
```

Тринадцать source mutation-тестов используют оригинальные бинарные записи: пропуск
второго файла S02 без MES, объединение двух карточек, неверный JP/указатель,
дубликат MES, удаление назначенного предмета/его поля, изменённая команда,
сохранение ○ и предмет с моделью только во втором файле. Синтетические
английские строки fixture не являются переводом или смысловой проверкой.
Вместе с пятью choice-extension и двумя candidate-тестами это20 segment-проверок.
Последний полный набор EN28.11.2026:123теста пройден.

Отчёт записывается только в `analysis/segmentation/<Sxx>_source_check.json`.
Смысл, независимая рецензия, размеры окон, build и runtime проверяются
отдельно. Начальный bank/preflight не доказывает интеграцию нового сегмента.
Текущий ISO этим инструментом не открывается на запись.


## Дополнительные аудиты без сборки

```powershell
python -X utf8 scripts/audit_segment_choice_extensions.py S03
python -X utf8 scripts/plan_segment_candidate.py S01 S02 S03 S04 S05 S06 S07 S08
python -X utf8 scripts/audit_segment_document_buffers.py S01 S08
```

Choice extension читает ELF-варианты и ограниченные stack-varargs.
В callee1D2F00 проверяются исходные инструкции: frame0x90, сохранение
шести регистров на+0x60..+0x88, обход указателей с шагом8. В caller
поддерживаются доказанные SD-слоты sp+0/+8; неизвестные/частичные stores
и изменение sp не принимаются. Седьмой вариант S03: record2D350,
после него нулевой terminator. Это статический состав, не прохождение.

Candidate planner сохраняет источники/SHA, CP932-размеры сNUL, категории
и конфликты по паре(file,pointer-field). Один offset в разных оверлеях
не конфликт; разные цели одного ELF-поля конфликтуют. Общие item-источники
связываются явными dependencies. План включает draft и сам ничего не
принимает, не заменяет bank manifest и не пишет ISO.

Document audit исполняет исходные208B80/208840 в существующем
`tests/news_mips.py` с текстом в изолированной памяти. На неперенесённых
S08CrimeFile338 получены817/608/621байт сNUL, Report339 —244/694;
страницы больше419 являются явным blocker. S01journal253/sports289
не превышают буфер, но ширина/переносы окна не установлены. После
редакторских изменений и реального переноса повтор обязателен;
динамические PIL/PIF требуют собственного бюджета. Это не плейтест.

Допустимые source-глифы включают○ истрелки, если их количество сохранено
поJP; новые glyphs остаютсяencoding/layoutblockers. Whitespace-target
разрешён лишь при исходном whitespace иявном
`source_blank_intentionally_preserved=true`, вMES иunmarked.
Для модели отсутствующего code-bound предмета проверяются точные
исходные bytes/JAL/delay аргументID; модельное отсутствие не скрывается.


## External documents28.11.2026

manifest.external_document_dependencies: список {key,source} на авторитетные
items.json/documents. Проверяются наличие единственного ключа, отсутствие
локального/внешнего дубля, original ELF flags/pointers/CP932 bytes и USпара,
команды/глифы цели. ВS13 ссылки0109/0128наS01, не доказательство read-dispatch.
Три negative paths покрыты тестами: неправильные JP bytes, несуществующий
ключ, local/external duplicate. Команда python -m unittest discover -s tests
дала125passed; focused test_segment*.py —22passed.


## Контрольная точка29.11.2026 и внешние AREA-вызовы

Все26подготовленных пакетов проверены, текущие локальные target-file SHA
совпали с ручными receipt/acceptance. Общий кандидат5552/5549,0конфликтов,
0stale dependency snapshots; 3одинаковых повтора inventoryUI.132tests passed.
Подробная сводка: [контрольная точка](en-source-review-checkpoint.md).

Новый scripts/check_area_choice_dependencies.py A01 проверяет12original
call slices/constant option arguments, флаги/ID/VA/указатели/полныеJPbytes
16уникальных кандидатных записей и hash/JP/EN авторитетных источников.
Один вызов имеет2различных candidate overlay; у остальных по1. Даже
единственный кандидат не доказывает loaded overlay, поэтому отчёт всегда
loaded_overlay_execution_verified=false. Два negative tests отвергают
изменённый code slice и pointer metadata. Base checker и extension audit
по-прежнему честно оставляют12cross-overlay calls unresolved в своём scope.

Все17документов повторно проверены на нынешних целях: final-document-buffer-check
в соответствующих сегментах + translation/reviews/final_document_buffer_summary.json.
Raw buffer blockers2(S08), максимум797. Для2noninventory PC-mail записей
проверка IMENU_READ условна: настоящий PC-reader и его лимиты неизвестны.
Audit item-links явно исключает их из inventory proof; тест отвергает
документ без item_id, если он не помечен как computer_mail_candidate.

No extra MES/page commands не означает no extra displays: автоматическая
пагинация может зависеть от LF/длины/renderer. Такой source-check никогда
не должен автоматически повышать layout/timing/build/runtime стадии.


## 29.11.2026 — прямые document-definition links и literal payload

После дополнительной независимой рецензии текущий кандидат5557/5554,
178определений/356полей,18документов. Проверены16прямых inventory-ссылок;
2computer_mail_candidate явно исключены из inventory-proof.
model_status=document_definition_link_candidate требует exact definition+0x44
→ association+4 → local document record VA, совпадающий item_id, непустые
source_document_keys и вопросы о runtime. Наличие модели само по себе
не доказывает выдачу. source_ascii_payload_preserved=true требует
исходный JP.isascii() и точное равенство target==JP, включая каждый bit.
Новые tests проверяют положительную цепочку, чужую association и изменение
literal; focused segment_sources18passed, полный набор137passed.
Все26текущих acceptance SHA и9файлов supplemental receipt перепроверены.
Прежние отчёты с другими ID — история; алиасы привязаны к файлу/record,
а не только к строковому ключу. Последние parser/item-link отчёты —
translation/reviews/final_document_buffer_summary.json и final_item_link_summary.json.
Ограничения layout/timing/dispatch/build/runtime этим не сняты.


## 29.11.2026 — bounded names/global ELF subsets

G05-A поддерживается отдельным read-only scripts/check_name_segment_sources.py:
SHA исходников из manifests, свежая extract_names.read_table JP/US, полный
character ID и3поля каждого ID,20байт record/flags/pointerVA/offset/CP932/NUL.
Полнота определяется character_ids, а не только редактируемым required_keys.
Контроль команд/глифов общий с check_segment_sources.target.
Локальные alias splits перечисляются отдельно;0не доказывает глобальные
consumer buffers или ширину. Tests5проверяют исходник и4negative paths.

G03-W: scripts/check_global_segment_sources.py сверяет bounded scope ranges
с required_keys,42local+9external authorities,32байта JP/US metadata, flags,
VA-переход0xFEF80, точные pointers/CP932/NUL, управляющие команды и подстановки.
US pairing basis читается человеком; matching bytes не доказывают смысловую
пару. Историческая S02copy не участвует в канонических refs. Tests6включают
удаление ключа одновременно с required_keys, чужие pointers/metadata и
утрату WPI. Полный148tests прошёл; после последней правки source/focused5+6.

Оба пакета имеют независимые coverage/receipts и current-SHA ledgers;
доказательства в translation/reviews/G05-A, G03-W. Общий read-only inventory
translation/plan/en_common_text_review_checkpoint.json добавляет81новую
локальную цель к прежним5557:5638/5635,0pointer-conflicts. Он не подключает
новые схемы к bank compiler/build и не повышает layout/runtime.


## 29.11.2026 — полная оставшаяся T/U/G-очередь

Обработаны24пакета; frozen scope1772fields =1769new targets +1уже готовый
TITLEprofile +2непрозовых source candidates без новогоEN. Назначение/полные
ключи/поля указателей — translation/plan/remaining_tug_scope.json. Повтор:
python -X utf8 scripts/audit_remaining_tug_sources.py. --freeze-scope
одноразовый, отказывается перезаписывать ручной snapshot.

check_segment_sources поддерживает manifest.external_prepared_mes_dependencies
{file,id,source,text_pointer_offset} и external_prepared_unmarked_dependencies
{file,key,source,pointer_offsets,source_entry_key?}. prepared_authority читает
точный entries/groups[].entries[] и известные старые схемы jp_offset/
pointer_offset или expected_jp/id; однозначность определяется полнымfile/key
и указателем, не ordinal CSV. Проверяются fresh original JP/USbytes, NUL,
metadata, fullMESID и сохранность commands/glyphs. Local/external не могут
перекрываться; ихunion обязан точно покрывать fresh originals.
T01:236/120local +185/140external;U01:134local +41external =175fresh.
Все choice_groups продолжают описывать полный fresh набор, включая refs.

check_item_subset_sources.py <G04-A..D> читает свежий originalcatalog, полные
JP/US structs/76байт record, numericID/category/model, name/description/model
VA→offset/CP932/NUL, assignedIDs и оба поля каждого предмета.152defs/304fields.
Empty description разрешён только с narrowflag и jp==target=='' при
исходном NUL:IDs20/16/17/999. Это сохранённые поля, не выдуманный текст.
Модель/definition не доказывает сцену выдачи или доступность attachment.

check_global_segment_sources.py поддерживает preserved_original_records
с полным exact original() snapshot и classification/reason. Они входят
в assignedranges/keys, но не в translated local_entries и не получают
новый target. Для2G03payload-кандидатов это pending visibility/classification,
не доказательство debug/невидимости. Sourcewhitespace только с узким
флагом и исходной whitespace-строкой; обычный текст так скрыть нельзя.

audit_remaining_tug_sources проверяет24source-reports, disjoint partition
новые/прежние/сохранённые и exactunion==frozen1772. Baseline targets
перечитываются из действующих authority JSON; старый длинный itemname
из исторического candidate не может перезаписать новое согласованноеимя.
Отдельная reviewer-находка исправлена: snapshot теперь включает5внешних
AREA01/MCMENU/предметных файлов, все прочие проверяемые dependencies и
оригинальные inputsha. Итоговый snapshot199файлов; новый regressiontest
не позволяет потерять5внешних карточек из хеш-снимка.

Полный173tests passed. Новые проверки покрывают неверные pointers/USpairs/
metadata/bytes, пропускkeyодновременносrequired_keys, потерюcommand,
ложныеempty/whitespaceflags, изменениеpreservedbytes, overlap/missing
partition и ошибочное предпочтение исторической цели действующей.

Manual review отдельно: remaining_tug_review_checkpoint.json фиксирует
24current acceptance/receipt SHA и точные reviewedkeysets для1769целей.
U01review175включает41contextkey, это не175новыхпереводов. ДляT01старый
Cfull681review сохраняется и дополняется7EnglishJP-rechecks другогоагента;
текущие2cardSHA берутсяизпоследнейдельты, анепереписываютсявстарыйreceipt.
G03-A3headingedits послеG03Goverallreceipt такжеимеютотдельнуюcurrentchain.
Авторскиеdraft/pendingполяисторичны; стадияневыводитсяавтоматическиизтестов.

Read-only candidate7446entries/7443uniquepointerfields,0conflicts. Эта
проверка не меняет compiler manifest/buildspec/ISO и не подтверждает
layout/timing/encoding/buffer budgets или runtime. G01freshparser8docs
0above419,max367,8staticlinks/12wordguards; selectedruntime node/read
dispatch/windowprofile остаются pending. ПрежниеS08capacityblockers
и sourceglyphblockers сохраняются.
