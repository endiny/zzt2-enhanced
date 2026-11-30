# Волны EN-перевода после начального пакета

Актуальный итог29.11.2026: S01–S23/U04/A01/A02 полностью независимо
проверены; изменённые цели повторно приняты. [Техническая сводка без
спойлеров](en-source-review-checkpoint.md). Записи ниже — история волн,
их прежние draft/pending не являются текущим статусом.


28.11.2026. Координатор `/root`; автор A `/root/author_s02` подготовил
S02/S05/S07, независимо проверил чужой S06 и пишет S09. Автор B
`/root/author_s03` подготовил S03/S04/S06/S08 и пишет S10.
Независимый `/root/reviewer` проверил S01–S05/S07 и читает S08.
Агенты меняют только назначенные сегменты/review; общие файлы — координатор.

## Первая контрольная точка: выполнена для исходников

S01 не переводился заново. S01–S07 полностью независимо сверены с JP,
US/null, ветвями и терминами; координатор прочитал весь связный EN,
предметные поля и документы с JP. Все принятые исправления повторно
проверены независимым агентом с новыми SHA. Нерешённые контекстные вопросы
сохранены; завершение review не означает закрытия этих вопросов.

| Сегмент | MES | Unmarked | Локальные item-поля | Документы/общие ELF | Review |
| --- | ---: | ---: | ---: | --- | --- |
| S01 | 103 | 104 | 16 | 2документа | 225ключей;11изменённых целей иmetadata повторно сверены |
| S02 | 126 | 108 | 38 | 3cooking choices | 275ключей;15изменений сверены |
| S03 | 76 | 63 | 12 | — | 151ключ;7изменений сверены |
| S04 | 148 | 139 | 44 | 9cooking stages | 340ключей;16journal records/15actual changes сверены |
| S05 | 43 | 27 | 10 | — | 80ключей;6изменений сверены |
| S06 | 213 | 71 | 10 | — | 292исходных ключа+2новых поля538;13правок иsupplement сверены |
| S07 | 60 | 20 | 14 | — | 94ключа;4правки иmetadata сверены |

Внешние предметные зависимости считаются отдельно и не дублируют новые
определения. Предметы0053/0181 S07 перенесены в ссылки на authority S04
после обнаружения двух конфликтов одинаковых ELF pointer-fields.
Авторский snapshot9/18 сохранён как история; текущий S07 —7items/14fields
и5external dependencies. Старые author-source-check не подменяют новые SHA.

Ручные доказательства: `translation/reviews/<Sxx>/coverage.json`,
`findings.json`, `recheck.json`, у S01 также `consistency_recheck.json`,
у S06 `supplemental_review.json`. Изменения координатора —
`translation/segments/<Sxx>/coordinator_edits.json`.
`acceptance.json` записывает проведённые ручные стадии и reviewed hashes;
исторические author draft flags не являются текущим общим статусом.

## Незакрытые смысловые/контекстные вопросы

- S01MES374: объект/пол при пропуске вJP; her не доказан по номеру строки.
- S02料理できる: completion/ability допускают разные чтения; редактура
  I hope the food's ready soon не объявлена доказательством ветки готовки.
- S02NPC27130/271B0 иS04record3C630: точные говорящие/пол требуют скрипта.
- S03описание0529/общие漏電: техническая формулировка остаётся общей
  редакторской задачей; вода/провода не добавлены из догадки.
- S06: суп/проливаемое количество, визуальный объект剣差し иконтакт411.
- S07MES028: субъект/направление;0145 остаётся textual_candidate безgrantID.
- Proposed чтения/названия не объявлены официальными. S04/S21 одинаковые
  ID проверены в обоих JP-контекстах; S21 ещё не approved.

## Предметы и меню: отдельное статическое исследование

Подтверждены ссылки item-definitions0109/0128 на документы S01.
После MES499 S06 установлен запрос538/Pirate Hat, без модели воверлее;
два новых поля и13ELF-инструкций независимо проверены другим автором.
Это не выполнение выдачи. [Доказательства](research/segment-item-links.md).

Базовый choice audit остаётся консервативным. Отдельный
`audit_segment_choice_extensions.py` разрешил2ELF-меню S02,
2ELF-меню S04 и7й stack-вариант S03. Проверены исходный callee varargs,
SD caller-sp+0/+8 итерминатор. Runtime choices/эффекты не исполнялись.
Ручные копии — `coordinator-choice-evidence.json` соответствующих сегментов.

## Файловая проверка и общий кандидат

Валидатор читает manifest/per-entry file исовокупность карточек,
живые MES/полныеID/CP932/NUL/указатели/metadata/SHA, назначенные поля,
внешние предметные зависимости иобщие ELF-записи. Исходные символы○/стрелок
сохраняются с encoding/layout blockers. Blank MES554 иLFunmarked
допускаются только при исходном whitespace иявном флаге.
[Схема икоманды](segment-source-validation.md).

Последний полный EN-набор —123теста, пройден. Двадцать segment-тестов
включают отрицательные случаи, stack proof иконфликты по pointer/file.
`plan_segment_candidate.py S01 S02 S03 S04 S05 S06 S07 S08`:
1699кандидатных записей,1696уникальных pointer-fields, конфликтов0,
два исходных arrow blockers S02. Это включает ещё draft S08 и не является
принятым пакетом или сборкой. Generated plan — `analysis/segmentation/`.

## Окна, документы, ISO и игра

Штатный JP-парсер исполнен на полных неперенесённых EN-документах:
S01journal253байта/sports289, окна неизвестны. S08photo36,card158/63
по страницам; CrimeFile338817/608/621 иReport339244/694 превышают419.
Это явные buffer blockers текущего unwrapped текста, а не причина урезать
смысл. После редакции/реального переноса нужен повтор с динамическим
бюджетом PIL/PIF. Ручная копия — S08/document-buffer-evidence.json.

Новые сегменты не подключены к активному bank; сборки и плейтеста здесь
не было. Изначальный ISO2066 соседний инженерный чат по новому решению
пользователя заменил на2067/defaults_only_v1 с BT/Saucepan. Этот чат
ISO/extracted/RU не меняет. Прежние preflight2066/2067 не доказывают
интеграцию новых текстов. Кастомный редактор/save metadata — отдельная
работа, её здесь не дублируют.

## Следующая волна и точка продолжения

S08 и S09 полностью независимо проверены, отредактированы координатором,
изменения повторно сверены с JP. S08:11findings/16keys, четыре документа
прочитаны целиком; нынешние unwrapped страницы338797/624/610,339251/694
по-прежнему превышают419. S09:299новых ключей и44external поля;
5исправлений повторно приняты. Реальные окна и выдачи остаются открытыми.

Текущие роли:

- Reviewer C (`/root/reviewer`) завершает независимую проверку S10;
  далее S11 stable draft105MES/122unmarked/31external items, без новых
  локальных определений.81точныйJP-дубль сS04 требует отдельной проверки
  вS11, reuse не считается одобрением нового контекста.
- Автор A (`/root/author_s02`) независимо проверяет чужой S12 после
  стабильного snapshot автора B; заранее читает весь JP102MES/56unmarked.
  Дальше после recheck — авторский S14.
- Автор B (`/root/author_s03`) завершает S12 и передаёт A, затем готовит
  S13:4ресурса M3_01/02/02_01/03,114MES/150unmarked, предметы вместе.
- Координатор прочитал полный связный EN S08/S09/S10 сJP/ветвями,
  принимает замечания, ведёт словарь/план/общие проверки и текущую документацию.

S04record35CE0 грамматически исправлен did I used to→did I use to,
отдельно повторно принят вreviews/S04/grammar_recheck.json; ledger обновлён.
S08формальный ранг Assistant Police Inspector подтверждён как проектный
выбор с ограничением исторической таблицы, не как официальное EN2010.

Далее ограниченные волны S14–S23 иобщие A/U/G по зависимостям;
не раздавать всю игру одновременно. Перед новым блоком читать актуальные
lessons/glossary/current-state и карточку; новые общие термины записывает
только координатор после проверки, proposed не official.

JSON подmanifest — текущие ручные источники. prepare*.py вкаталогах
сегментов сохраняют первоначальное созданиеdraft ипри повторе могут
перезаписать правки. Не запускать их поверх reviewed JSON; сначала
перенести coordinator_edits, затем заново подтвердить review/SHA.


## Продолжение28.11.2026 — S01–S12 source review, S13 draft

S10: полный independent review +17изменённых целей повторно проверены,
S11:105MES/122unmarked/31externalitems (62поля), два editorial исправления
независимо повторно приняты. S12:102MES/56unmarked/6item fields/2docs;
координатор независимо от автораB прочитал все166ключей сJP/US/ветвями,
внёс10правок, C повторно сверил все10и полное письмо. acceptance.json
S10/S11/S12 записаны после совпадения SHA с рецензией. Layout/runtime
и контекстные вопросы остаются; draft flags автора не являются approval.

АвторыA/B завершили соответственноS11/S12 и получили usage limit;
новую независимую рецензиюA S12 не выполнил. Его review-plan не approval.
Координатор закончил S12card, полный baseline review и32новых item-поля
S13; C работает над полнымS13review. Не приписывать завершениеS13 авторуB.

S13 stable draft:114MES/150unmarked/16items32поля,36externalitems72поля,
2externaldocsS01. Модели52, queue40покрыта;19меню разрешены. M3_03
имеет57unmarked при0MES. ВсеJPпрочитаны доUS; timing unknown, новых
показов нет. При сборке исторического draft исправлен неполный054:
только You're beautiful, and..., без дополнительной free ride/but из выбора.
External docs проверяются по оригинальным ELF record/pointer/JP bytes/US/
командам; local/external duplicate и неправильные JP bytes отвергаются.
22focused segment tests и полный125tests passed. Полный текст сохранён,
никакого сокращения ради строк. ISO/active manifest/RU/extracted не менялись.

Точная точка: C fullS13review → coordinator EN/JP editorial → C recheck;
координатор начинает JP-firstS14. ДалееS15–S23 ограниченными волнами,
общиеA/U/G по зависимости. Нет игрового подтверждения новых сегментов.


## Продолжение28.11.2026 — S13/S14 приняты, S15–S17

S13full370keysreview и7meaningкоррекций приняты повторно C. S14full266keys,
47exactJPreuse прочитаны,5изменений принятыC; acceptance сSHA сохранены.
S14hisboss/選択в34290/говорящий3A610 явноpending, не скрыватьихзаreviewed.
S15full142keysreview,7minorENизменений внесены (сохранён хорошийUSmap),
recheckC вработе. S16draft82MES171unmarked5newitems10fields38external,
2ELFglobalmenuварианта и1brochure229; C получаетfullreview.98exactJPдублей
сsourcekey/SHA, originalblank19680ASCIIspaceотдельно.42model+162текстовый
candidate filledjerrycan, неgrantproof. MenuELFcall0x3DD0→Getin/Stay out
проверенextensionaudit, базовыйsourcecheckчестносохраняетunresolvedвсвоём
узкомscope. S17draft60MES19unmarked1newcompass2fields1external,6menus.

Точнаяточкапродолжения: C S15recheck→S16fullreview, rootJP-firstS18;
S17fullreviewтолькопослеS16. ЗатемS19–S23ограниченнымиволнами. Всеdraft
неинтегрированы, timingunknown/layout/runtimepending. prepare_draft.py
историческийиотказываетсяпереписыватькарточки. TSVdraft неактуальнееJSON.


## Продолжение28.11.2026 — S01–S17 reviewed, S18/S19 draft

S15/S16/S17 полностью JP/US/EN-reviewed независимым C, все7/2/2изменения
повторно приняты с финальнымиSHA; acceptance.json сохранены. S16поздний
keepsake of my late friend отражает形見, раннийforgottenitemнепереименован.
S17 sir/Mr.Sudoсохраняютстаршинство/reveal безновогоменторства, PhotoGirl
Compassпроектноеназвание. Итого reviewed S01–S17, layout/contextpending.

S18draft:197MES/135unmarked/30newfields/10externalfields/4docs,19menus;
C fullreview376keys вработе. ДевятьJPblankMESнепереведеныизUSдобавлений.
Все4документаполные:школьнаягазета259/reportcard257/journal256/lecture258.
Native raw pages газетные266/279/214,report183/262,journal285,lecture196,
все<419, dynamicnames/реальныеширины/пагинацияpending. Газетноеowner'sdaughter
явнообозначенокакpotentialoverreadдоindependentreview. S19draft133MES/
86unmarked/6newfields/8externalfields; gymkey43absenttextualcandidate,
MES184+45ED0, exactgrant/useIDнеустановлен.19base+1stackmenu(9options;10stop-вариантов — отдельныеbase menus)
разрешеныраздельно, всехбессмысленноодинаковымиstopinsultingнеподменять.

ОбщийкандидатS01–S18:4068entries4065unique pointers,0conflicts,
2исходныхS02arrowblockers. Полный125testsпрошёлпослепоследнегоизменения
валидатора, дальше менялисьтолькопереводныеисточники. ISO/activebank/RU/
extractedнеизменны. Точнаяточка: C S18fullfindings→rootedit→Crecheck,
затемC S19review; rootJP-firstS20, затемS21–S23/A/U/Gподзависимости.


## 29.11.2026 — завершена сюжетная волна и зависимости

Полные независимые рецензии и связная EN-редактура завершены для S01–S23,
U04, A01, A02. Все изменения повторно приняты, включая общие4поляS02 и
одно полеS07. 26acceptance ledgers сопоставлены с текущими SHA локальных
карточек, расхождений нет. U04полные235JP/US/EN, две таблицы6×6 и длинные
выводы прочитаны вручную; генератор не считался рецензентом. A01/A02 по27
ключей проверены независимо, уA01 отдельно16кандидатных меню-записей.

S01–S23:2644MES/2236unmarked. ОбщийкандидатсU04/A01/A02:5552записи,
5549уникальныхpointer-fields,0конфликтов;176новыхitem definitions352поля,
17документныхблоков. Три повторауказателей — одинаковоеобщееinventoryUI.
Всеexternalauthorities проверены, stale snapshots0. Полный132tests passed.
ДляA01 добавленвоспроизводимыйread-onlycheck_area_choice_dependencies:
12calls/16uniqueoptions/1ambiguity, загруженныйoverlayвсегданеподтверждён.

Последняясыраяпроверка17документовсохраненавfinal-document-buffer-check
иобщейfinal_document_buffer_summary.2S08документавыше419, максимум797;
2PC-блокаусловнотестированычерезIMENU_READ, фактическийPCreaderunknown.
Статическиподтвержденыdefinition/association links240,274,275, но не
runtimegrant/selection. Исходноепротиворечиеоднойдатыпредмета/документа
сохранено, обадатыJPнеисправлялись. Краткая сводка — отдельныйдокумент.

Точнаяточка:волнаисточниковзавершена, сотрудникибезнезакрытыхпоручений.
Дальше реальныепрофили/тайминг/буферы/dispatch иоставшиесяобщиеочереди
T01/U01–U03/G01–G05/X01ограниченнымиволнами. Банк/ISOвэтомэтапене
интегрировались, RU/extracted/originalISOнеизменны. Общиеочередицеликом
необъявленыготовыми. Вчате—толькообъём/статус/проверки, безспойлеров.


## 2026-11-29 — EN: финальная проверка документных привязок

Исправлены две тематические привязки по прямым оригинальным указателям;
добавлены4поля определений и1точный ASCII literal. Прежние документные
JP/EN не изменены. Независимый рецензент проверил дельту9файлов, новые
JP/US/EN, все16inventory-ссылок и2исключения PC-reader; замечаний к целям
не осталось.26ручных acceptance ledgers и текущие SHA повторно совпали.

Итог:5557записей/5554уникальных поля указателей,0конфликтов,178новых
определений/356полей,18документных блоков. Полный137tests passed;
отрицательные проверки ловят чужую ассоциацию и изменённый literal.
Ограничения прежние: реальные окна/тайминг/динамика/выдачи/read-dispatch,
2глифа и2документа выше419. Проверка16прямых ссылок не доказывает runtime.
Следующий шаг — профили/буферы/dispatch и оставшиеся общие очереди
ограниченными волнами. ISO/active bank/RU/extracted эта волна не меняла.
[Сводка без спойлеров](en-source-review-checkpoint.md); точная дельта —
translation/plan/document_binding_correction_journal.json, независимый
receipt — translation/reviews/document-binding-correction/final_receipt.json.



## 29.11.2026 — первая общая волна G05-A/G03-W

Root написал39полей13полных записей G05-A и42сообщения G03-W. C сначала
read-only исследовал G03-W, затем независимо прочитал root targets:39name
и51global key (42new+9external).0name findings;1global editorial correction
принята и повторно JP-проверена, остальные50global targets unchanged.
Root отдельно прочитал connected EN и сохранил acceptance/current SHA.

148tests passed; новые name/global focused5+6, после финальной правки
повторены. Общий read-only candidate5638/5635,0pointer conflicts; активный
банк/ISO/RU/extracted не менялись. Parent G05/G03 остаются partial:279/383
кандидатов исходных очередей вне подготовки. Старые26пакетов приняты как
раньше, их не перегенерировать. Подробности в en-common-text-wave.md.

Точка продолжения: G05-B CHAR35/36/38–48,13records39fields not authored,
полный исходный scope в en_common_text_review_checkpoint.json. Отдельно
проследить реальный Give consumer и ресурсы Warm/Eat/Save: textual
messages не доказывают покрытие графических/иных labels. Окна/буферы,
подстановки/тайминг/runtime pending. C завершил поручения; A/B не
перезапускались после usage limit. Вчате без сюжетных подробностей.


## 29.11.2026 — G05-B, следующая ограниченная группа

Root подготовил CHAR35/36/38–48:13полных записей39полей. C независимо
JP-first проверил все39, предложил1minor finding на2surname-поля. Root
принял точность должностной функции; C повторно JP/US/connected EN
проверил обе правки и неизменность остальных37targets/all39bindings.
Current receiptSHA совпал с acceptance. Sourcecheck после правок прошёл,
5existing focused tests passed до правок; shared code unchanged,148full
предыдущей волны не повторялся.34goodUS retained,5JP details restored.

Общий read-only inventory5677/5674,0pointer-conflicts. G05исходный остаток
240полей; G03остаётся383кандидата. User width feedback планируется по ходу
плейтеста и не закрывает actual profile/buffers/consumer/runtime. ISO/active
bank/RU/extracted не менялись. C завершил поручение. Следующий G05-C
CHAR49–52/54–61,36полей, ещё не написан; literal NPC placeholders сначала
классифицировать. Exact scope — en_common_text_review_checkpoint.json.


## 29.11.2026 — все оставшиеся T/U/G кроме X01

По прямому запросу пользователя rootвзялG01/G02/G03/G05;новыйauthorT01
написалT01,затемG04;новыйauthorU написалU02/U01/U03. Cнезависимо
проверилT01/UI/G05,authorUпроверилчужиеG01/G02/G04иотдельно356nativeEN
T01,authorT01проверилrootG03. Ниодин авторане считалсясвоимindependent
JP-рецензентом. Все3завершилипоручения.

Все1769новыхцелейв24пакетахнезависимоприняты;всеизмененияповторноJP
проверены. Originalremaining1772учтён:1TITLEprofileбылужеготов,2G03
sourcepayloadsоставленыбезновогоtargetдоclassification. Actualkeycoverage
иcurrentSHAвсех24receipts/ledgersпроверены. T01цепочкаCfull681→7native
Englishedits→JP-recheck;G03A3терминологическихправкиимеютcurrentreceipt,
прошлыйG03Goverallснимокисторический. U03всего19policydeltasплюс2editorial
правки;CRLFreverseSHAдоказалотсутствиеcollateralmetadatachange.

173testspassed,24sourcechecks,currentbaselineauthoritytargets,199input
SHA. Newcandidate7446/7443,0conflicts. Frozen1772scope/проверкаdisjoint
partitionисвнешних325T/41Urefsнеэквивалентныlayout/runtime. G01все8
новыхdocпрямыхlinksподтверждены12wordguards,parsermax367/419;оригинальную
item110/readheaderаномалиюнеперепривязалитематически.

Подробныйотчёт:en-common-text-wave.md. Текущаяточка—
translation/plan/remaining_tug_review_checkpoint.json иsource_checkpoint.
Прежниеnext-G05-C/draftвнизу—история. X01нетронут,графикавотдельнойзадаче.
Дальшеencoding/window/buffers/composition/timing/consumer→интеграцияи
плейтест.33новыхglyphrecords/14T01unresolvedcallsипрежниеS02/S08blockers
открыты. ISO/activebank/buildspec/RU/extractedнеизменялисьэтойволной.
