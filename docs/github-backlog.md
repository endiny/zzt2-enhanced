# Бэклог в GitHub Issues

Снимок:29.11.2026. Основной трекер задач — GitHub; технические исследования
и история проверок остаются в docs/. Все названия/описания issues на английском.

## Проверки

Все плановые проверки собраны в [#1 — Verification checklist](https://github.com/endiny/zzt2-enhanced/issues/1).
Результаты писать в комментарии: язык, SHA сборки, сцена/действие, наблюдение
и кадр/лог. Файловая проверка не закрывает игровую; EN не подтверждает RU.
Новая чёрная титульная карточка уже включена в текущий ISO и присутствует
только как пункт проверки, а не как незавершённая реализация.

## Реализация

Одна задача на отдельный результат; исходные offsets и большие таблицы
в issue не копируются. Их заменяют ссылки на техническую документацию.

| Issue | Task |
| --- | --- |
| [#2](https://github.com/endiny/zzt2-enhanced/issues/2) | Fix automatic news subtitle timing |
| [#3](https://github.com/endiny/zzt2-enhanced/issues/3) | Translate the remaining eight map district labels |
| [#4](https://github.com/endiny/zzt2-enhanced/issues/4) | Localize detailed map, legend and navigation labels |
| [#5](https://github.com/endiny/zzt2-enhanced/issues/5) | Localize remaining map atlas markers |
| [#6](https://github.com/endiny/zzt2-enhanced/issues/6) | Replace graphical TP panels with BT |
| [#7](https://github.com/endiny/zzt2-enhanced/issues/7) | Translate standalone IMR headings |
| [#8](https://github.com/endiny/zzt2-enhanced/issues/8) | Localize the settings screen graphics |
| [#9](https://github.com/endiny/zzt2-enhanced/issues/9) | Localize the results screen graphics |
| [#10](https://github.com/endiny/zzt2-enhanced/issues/10) | Finish the remaining graphic-text inventory (X01) |
| [#11](https://github.com/endiny/zzt2-enhanced/issues/11) | Replace remaining provisional text-window profiles |
| [#12](https://github.com/endiny/zzt2-enhanced/issues/12) | Implement a full custom-name editor |
| [#13](https://github.com/endiny/zzt2-enhanced/issues/13) | Make legacy translation audits consume PO text |
| [#14](https://github.com/endiny/zzt2-enhanced/issues/14) | Connect Weblate to the PO workflow |
| [#15](https://github.com/endiny/zzt2-enhanced/issues/15) | Add CI for catalog and tool checks |
| [#16](https://github.com/endiny/zzt2-enhanced/issues/16) | Implement distributable patch packaging |
| [#17](https://github.com/endiny/zzt2-enhanced/issues/17) | Translate project documentation into English |
| [#18](https://github.com/endiny/zzt2-enhanced/issues/18) | Resolve the 65 deferred Russian chapter-one fields |
| [#19](https://github.com/endiny/zzt2-enhanced/issues/19) | Migrate Russian translation sources to PO |
| [#20](https://github.com/endiny/zzt2-enhanced/issues/20) | Localize the Russian map title |
| [#21](https://github.com/endiny/zzt2-enhanced/issues/21) | Localize the Russian local-information card |
| [#22](https://github.com/endiny/zzt2-enhanced/issues/22) | Implement Russian map-value positioning |
| [#23](https://github.com/endiny/zzt2-enhanced/issues/23) | Localize Russian weather and disaster values |
| [#24](https://github.com/endiny/zzt2-enhanced/issues/24) | Localize Russian district names |
| [#25](https://github.com/endiny/zzt2-enhanced/issues/25) | Localize remaining Russian shared-map controls |
| [#26](https://github.com/endiny/zzt2-enhanced/issues/26) | Localize Russian detailed map and navigation |
| [#27](https://github.com/endiny/zzt2-enhanced/issues/27) | Localize Russian map atlas markers |
| [#28](https://github.com/endiny/zzt2-enhanced/issues/28) | Localize Russian temperature panels and HUD labels |
| [#29](https://github.com/endiny/zzt2-enhanced/issues/29) | Replace temporary English inventory buttons with Russian |
| [#30](https://github.com/endiny/zzt2-enhanced/issues/30) | Localize Russian standalone IMR headings |
| [#31](https://github.com/endiny/zzt2-enhanced/issues/31) | Localize Russian settings graphics |
| [#32](https://github.com/endiny/zzt2-enhanced/issues/32) | Localize Russian results-screen graphics |
| [#33](https://github.com/endiny/zzt2-enhanced/issues/33) | Inventory remaining Russian graphic text |

## Метки и шаблоны

### Запланировано локально, issue ещё не создан

- **Ship an optional 60 FPS PCSX2 patch for the Japanese release.**
  Отдельный PNACH, штатные 30 FPS в ISO; включение/выключение с перезапуском,
  проверка обычных сейвов 30↔60 и привязки к переводному ELF/оверлеям;
  перенос Souzooka US→JP и исследование обходов ограничений HUD/PSS/лодки/лавины,
  проверка исходных байтов и конфликтов, метаданные совместимости поставки,
  файловая и игровая приёмка. Сначала EN; RU подключается и проверяется
  отдельно. [План и критерии готовности](research/60fps-patch.md#план-отдельный-опциональный-pnach).
  Реализация не начата; GitHub issue этим этапом не публиковался.

### Существующие метки

Метки: type (task/bug/verification/research), язык EN/RU, область
graphics/engine/translation/tooling/release. Приоритет задаётся для
срочного рассинхрона и отложенного редактора имён/документации.
RU-задачи и будущий перевод документации помечены status:deferred.
Отсутствие deferred не означает разрешение начать все задачи одновременно.

Два коротких шаблона находятся в .github/ISSUE_TEMPLATE/:
Task (цель + критерий готовности) и Bug report (проблема + воспроизведение
 + кадр/лог). Ссылка в выборе шаблонов направляет результаты проверок в#1.
Метки описаны в.github/labels.json; повторная настройка без удаления чужих меток:

```powershell
python -X utf8 scripts/sync_github_labels.py
```

Скрипт использует существующий вход Git Credential Manager или GH_TOKEN/
GITHUB_TOKEN; значения учётных данных не печатаются. Создано14меток.

Перенос бэклога сам по себе не является source/layout/runtime проверкой.
Старые документы next-steps/checklist могут содержать исторические пункты;
актуальные завершения сверять с current-state и связанными квитанциями.

