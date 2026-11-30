# G05-A — независимая полная рецензия C

Все13полных character records127–139 и39полей прочитаны полностью: сначала fresh JP из extract_names.read_table, затем fresh US по полному ID/полю и EN. Каждый display/surname/given имеет собственный ключ, полный JP/US/EN, исходные привязки и вердикт в coverage.json. Обязательных правок нет.

Проверены роли, исходная степень раскрытия display, отличительные описания, семья/пол, признаки утраты предмета, поведение и стаж. Guest подтверждён контекстом банкета и существующим EN; общего Customer без основания не добавлено. Точные решения в findings.json. Вопрос добавления отдельной статьи Guest в общий словарь оставлен координатору как редакторская поддержка, не blocker целей.

Source check независимо повторён:39полей,13records, оригинальные SHA/20byte tables/flags/pointerVA/fileoffset/CP932/NUL/US,0duplicate pointers,0localalias targetsplits. Все5focused tests повторены и прошли. Машинная проверка отдельно от ручной рецензии.

final_receipt.json сохраняет точные SHA names.json и manifest.json. Независимое одобрение относится только к смыслу/английскому этих39полей. Выбор consumer Give между display/surname/given, доступность13персонажей, реальные widths/buffers/globalaliases и manual timing не доказаны. Длинные роли не сокращались ради гипотетического лимита. ISO/activebank/extracted/RU не менялись.

Точка продолжения: координатор читает связный EN и создаёт acceptance ledger по finalSHA. При новых правках — независимая повторная JP-сверка изменённых полей. Исследование G03-W отдельно и не является approval будущих переводов.
