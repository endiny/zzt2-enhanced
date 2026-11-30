# Независимая проверка коррекции document bindings

JP-first стадия выполнена: прочитаны четыре исходных поля двух новых item definitions и полный literal ASCII read. Проверены все 15 ранее назначенных inventory documents с корректировкой двух ID и дополнительный прямой read для прежнего item145: всего16 direct links. Все12 original instruction word guards совпали. Исходные поля/bytes/SHA и точные смещения сохранены в new_source_records.json и jp_static_baseline.json.

Точная адресная формула: catalog record+0x44 = initializer definition(record+8)+0x3C; association+4 содержит VA read record. Это файловые статические привязки. Заполнение выбранного runtime node+0xC, выдачи, спецдействия и фактическое исполнение reader не трассированы.

## Ожидаемый следующий этап

После стабилизации координаторского baseline translation/plan/document_binding_correction_baseline.json и исправленных целей:

- Независимо прочитать все4 EN-поля новых definitions по JP/US, проверить личные имена/родство/термины и отсутствие лишних фактов.
- Сверить literal read побайтно с оригиналом, включая пробелы, LF, конечный LF и NUL-границу; не переводить payload как обычную прозу.
- Проверить два переназначенных read ID и все внешние ссылки S07/S08/S10/S12/S14/S23, включая manifests/required keys/dep sources/explicit historical aliases.
- По coordinator baseline доказать неизменность обоих полных прежних read bodies, исходных JP и всех остальных целей; новые4поля и literal отделить от metadata-only diff.
- Повторить source-check, direct links, native parser только в применимом reader scope; отдельно сохранить реальные окна, динамику, timing и runtime pending.
- Записать финальные SHA и точный проверенный scope. Не обновлять старые acceptance-файлы молча и не превращать исторические thematic keys в достоверные исходные ID.

Новая metadata/EN пока не одобрена. Исторические смысловые рецензии прежних read bodies не доказывали точный itemID. Точка продолжения: ожидание готовых целей и baseline; затем полная независимая сверка коррекции.

## Итоговая независимая проверка

Проверены и приняты ровно четыре новых EN-поля и один literal read. Новых target findings нет; решения в findings.json. canonical_delta_check.json доказывает точные разрешённые изменения9baseline files: все прежние item rows неизменны; все6старых документов затронутых карточек сохранили JP/EN/US и все непереназначенные поля. Два прежних полных read bodies не редактировались. Required keys, counts, четыре external refs и scoped historical aliases проверены.

final_static_links.json повторяет12original guards и16inventory direct links; две компьютерные записи остаются noninventory exceptions. final_native_parser_check.json содержит isolated native parser: literal152байта с NUL, переназначенные прежние тела158/63 и271/201/14. Известные S08pages797/624/610 и251/694 по-прежнему превышают419; они не сокращены и blocker не закрыт.

Все6source checks и18focused tests независимо повторены и прошли, включая отрицательные wrong-association и changed-bit cases. Машинная проверка отдельно от ручной рецензии.

final_receipt.json содержит финальные SHA9изменённых canonical files, collateral snapshots и baseline/journal. Одобрение ограничено указанной коррекцией. Исторические26ledgers требуют explicit supplemental updates; старые ключи не переписаны молча. Выдачи, runtime node, фактическое чтение, окна, dynamic budgets и timing не подтверждены. ISO/build/RU/extracted не менялись.

Точка продолжения: координатор обновляет supplemental ledgers/counts/aliases по final receipt SHA. Новые цели требуют повторной независимой JP-сверки изменённых ключей.
