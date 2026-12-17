# Forge & Die II — Simulator

Тестовый проект создаваемый для развлечения 

Симулятор настольной игры **Forge & Die II** (rogue-like, 1 игрок).
Прогоняет тысячи партий по заданным правилам, собирает статистику
(смертность по этажам, скорость прокачки, экономика) и помогает
балансировать игру.

## Правила

Полные правила: [RULES.md](RULES.md).

Правила — это «источник истины». Симулятор реализует их; числа
(HP, AT, DF, пороги XP, награды, цены) хранятся в `data.py`
и соответствуют таблицам из `RULES.md`.

## Структура проекта

|        Файл        | Назначение                                                                            |
|:------------------:|:--------------------------------------------------------------------------------------|
|     `RULES.md`     | Правила игры (источник истины)                                                        |
|    `config.py`     | Константы проекта: версия, лимиты, пути, значения по умолчанию                        |
|     `data.py`      | Игровые данные: классы, предметы, монстры, тайлы, события. **Только читается**        |
|   `simulator.py`   | Движок: ходьба по полю, свободная фаза, разрешение тайлов, главный цикл партии        |
|     `combat.py`    | Бой: раунды, инициатива, действия, способности в бою, награда                         |
|   `equipment.py`   | Снаряжение и эликсиры: пересчёт характеристик, предметы, торговец, сокровищница       |
|    `solvers.py`    | Шаблон решателя за команду и фабрика профилей                                         |
|     `rusher.py`    | Профиль `rusher`: быстрый и агрессивный бот                                           |
|    `cautious.py`   | Профиль `cautious`: осторожный бот (копия `rusher.py` с другими настройками)          |
|    `balanced.py`   | Профиль `balanced`: сбалансированный бот (копия `rusher.py` с другими настройками)    |
|    `msolver.py`    | Решатель за противников (монстров, обитателей лагерей, мимиков)                       |
|   `run_player.py`  | Tkinter-обозреватель прогона: таблица партий, сводка, гистограммы, TSV                |
|  `game_player.py`  | Tkinter-плеер одной партии: карта этажей, таблица шагов, свойства, график             |
| `combat_player.py` | Tkinter-плеер одного боя: бойцы / раунды / противники, действия раунда                |

## Состав модулей

### `config.py`
- `PROJECT_VERSION` — версия проекта.
- `LOGS_DIR` — папка логов.
- `DEFAULT_GAMES` / `DEFAULT_PROFILE` / `DEFAULT_CLASS` — значения по умолчанию.
- `MAX_FLOOR_STEPS` / `MAX_COMBAT_STEPS` — защиты от зацикливания.
- `MAX_POINTS` — лимит точек графика.

###`data.py`
- `CLASSES` — таблицы классов по уровням.
- `STARTING_EQUIPMENT` — стартовые предметы.
- `CAMP_CLASS` — классы обитателей лагерей.
- `MONSTERS` / `MONSTER_POOLS_BY_FLOOR` — монстры и пулы по этажам.
- `RACE_NAMES` — названия рас (`gbl`/`orc`/`dmn`) для плееров.
- `SPECIAL_MONSTERS` — особые монстры (Minotaur Guard, Дракон, Гигантская крыса).
- `MIMICS` — мимики сокровищниц.
- `TILES` — 61 тайл.
- `TileType` / `Action` — перечисления.
- `CAMP_LEVEL_TABLE` / `CAMP_ENEMY_MAX` / `CAMP_NEUTRAL_MAX` — таблицы найма.
- `EQUIPMENT_QUALITY_TABLE` / `ELIXIR_QUALITY_BY_FLOOR` — таблицы сокровищницы и торговца.
- `EQUIPMENT` — предметы и эликсиры.
- `ABILITIES` — описания способностей.
- `EVENTS` — 20 карт событий.

###`simulator.py`
- Утилиты:
  - `roll_d6` — бросок кубика.
  - `snapshot_boiets` — снимок бойца для лога.
- Инициализация:
  - `create_boiets` — боец класса/уровня.
  - `create_party` — команда со стартовым предметом.
  - `create_floor_state` — этаж: тайлы, колоды, позиция.
- События:
  - `eval_condition` — вычисление условия.
  - `resolve_select` — выбор бойцов.
  - `play_event_rules` — проигрывание правил (d6 здесь).
  - `apply_event` — применение без бросков.
  - `tick_active_effects` — тик длительных эффектов.
- Свободная фаза:
  - `cleanup_dead` — уборка трупов.
  - `check_level_up` — повышение уровня.
  - `_apply_drink` — исполнение напитков.
  - `free_phase` — последовательность начала хода.
- Монстры:
  - `draw_monsters` — монстры по формуле тайла (через `build_from_source`).
  - `build_camp_monsters` — обитатель лагеря.
  - `build_event_monsters` — монстры из события (через `build_from_source`).
  - `build_mimic` — мимик (через `build_from_source`).
  - `make_fighter_copy` — боевая копия с эффектами.
- Тайлы:
  - `_roll_camp` — броски найма.
  - `_camp_available` — варианты в лагере.
  - `_camp_snapshot` — снимок лагеря.
  - `_ensure_monsters` — сбор боевых экземпляров.
  - `resolve_tile` — предложение `list[Action]`.
- Партия:
  - `finalize_game` — финализация лога.
  - `play_one_game` — главный цикл партии.
- Прогон:
  - `make_run_id` — id прогона.
  - `print_progress` — строка прогресса.
  - `run_simulation` — прогон N партий.
- CLI:
  - `parse_args` — аргументы CLI.
  - `main` — точка входа.

###`combat.py`
- `AbilityState` — состояние способности (лимиты, `stock`).
- `roll_d6` — дубль, чтобы не было цикла.
- `build_from_source(ref)` — боевой экземпляр по `ref` (+ `source` внутри).
- `_execute_action` — исполнение решения решателя; `attack` / `stk` / `sprk` / `heal` / `smm` / `flee`.
- `run_combat` — раунды, инициатива, награда.

**`equipment.py`** — снаряжение и эликсиры.

- `get_equipment` / `get_quality` / `get_slot` / `is_elixir` — доступ по коду.
- `recalc_stats` — пересчёт характеристик (bonus + ability из класса и предметов).
- `grant_item` — выдача предмета.
- `collect_trash` — возврат в колоды.
- `trim_inventories` — проверка уникальности (кроме эликсиров) + обрезка до 6.
- `_roll_quality` / `resolve_treasure` — сокровищница.
- `resolve_trade` — сделки торговца.

**`solvers.py`** — шаблон решателя.

- `PROFILE_NAMES` — белый список профилей.
- `Solver` — интерфейс (`move`/`decide`/`distribute`/`trade`/`drink`/`combat_action`).
- `make_solver(profile)` — фабрика профиля.

**`rusher.py`** (и копии `cautious.py` / `balanced.py`) — профиль бота.

- `STK_HP_PCT` / `HEAL_HP_PCT` — пороги стойкости и лечения.
- `Profile(Solver)` — обёртка над `bot_*`.
- `bot_move` / `bot_decide` / `bot_distribute` / `bot_trade` / `bot_drink` / `bot_combat_action` — решения 
  профиля.
- `_item_value` / `_fits_class` / `_heal_amount` / `_available_elixirs` — хелперы.

**`msolver.py`** — решатель за противников.

- `STK_HP_PCT` / `HEAL_HP_PCT` — пороги (независимы от профилей).
- `MSolver` — атака + умения `stk`/`sprk`/`heal`.
- `make_msolver()` — фабрика.

**`run_player.py`** — обозреватель прогона.

- `RunPlayerApp` — таблица, сводка, графики, TSV.
- `NewRunDialog` — диалог «Новый прогон».
- `load_run` / `compute_stats` — загрузка и статистика.
- `load_settings` / `save_settings` — настройки.

**`game_player.py`** — плеер одной партии.

- `GamePlayerApp` — карта, шаги, свойства, график.
- `compute_series` — метрики по шагам.
- `open_boiets_details` — диалог деталей бойцов.
- `tile_type_name` / `action_name` / `result_name` / `equipment_name` — имена.
- `load_settings` / `save_settings` — настройки.

**`combat_player.py`** — плеер одного боя.

- `CombatPlayerApp` — бойцы, раунды, противники, действия.
- `opponent_name` / `opponent_stats` / `result_name` / `combat_title` — имена и статы.

## Архитектура и соглашения

**Версионирование.** Версия одна — `PROJECT_VERSION` в `config.py`. «Forge & Die II» — название игры. Версия 
правил отдельно не ведётся.

**Индексация.** Везде 0-индексация: данные, логи, код. `+1` — только в UI при показе (этажи, позиции, id 
монстров).

**`data.py` только читается.** Никакая мутация данных игры в `data.py` недопустима. Изменяемое состояние живёт
 в копиях:

- тайлы этажа — в `floor_state["tiles"]` (копии из `data.TILES`);
- бойцы — в `party`;
- противники — в боевых экземплярах (`draw_monsters` / `build_camp_monsters`).

**Решатели (`Solver`).** Движок не знает, кто принимает решения: `play_one_game` получает готовый `solver` и 
зовёт `solver.move/decide/distribute/trade/drink/combat_action`. `make_solver(profile)` — фабрика: 
`"rusher"`/`"cautious"`/`"balanced"` → `Profile()` из одноимённого модуля (`human`/`nn` — после 8.0). 
CLI: `--profile rusher|cautious|balanced`. Противники — **отдельный** `MSolver` (`msolver.py`), не `Solver`: 
решения за монстров — «ведущий», не игрок. `run_combat` получает оба (`solver`, `msolver`); на каждую очередь 
вызывается `combat_action(state) -> {"kind", "target"}` (`kind`: `"attack"` | `"skip"` | id умения; `target`: 
список целей). Реализованы `attack`, `skip`, `stk`, `sprk`, `heal`; остальные умения — `ValueError` (6.6+).

**Логи — для плееров, не для чтения глазами.** В логах коды/ссылки (`tile_id`, `source` = `{type, pool, 
monster}` / `{type, class, level}`, `action` как int). Имена восстанавливаются из `data.py`. `combat_log` 
самодостаточен: не требует соседних шагов (в нём `party` на начало боя, `monsters`, `rounds` с 
`hp_start_round`/`initiative`/`actions`, финальный раунд-снимок, `result`, `xp_gained`/`gold_gained`).

**`party` в шаге — после хода.** Трупы (`hp=0`) живут в `party` до начала следующего хода: чистка — в 
`free_phase` (`cleanup_dead`). «До боя» — из `combat_log["party"]` и `hp_start_round`; «до шага» — из 
предыдущего шага.

**Снаряжение.** `data.EQUIPMENT` — список предметов; ссылка на предмет везде — строка `code` (`"UW01"`), имя 
резолвится из `data.py` по коду. У бойца: `inventory` (список кодов в порядке получения), `equipped_weapon`/
`equipped_armor` (код или `None`). Бонусы дают только экипированные W/S и все аксессуары (`slot == "A"`) из 
`inventory`. `at`/`df`/`max_hp` — кэш в бойце, пересчитывается `recalc_stats` (база класса + снаряжение); 
триггеры — `create_boiets`, `free_phase` (после `check_level_up`). `check_level_up` лечит на чистую классовую 
дельту (`base_hp[new] − base_hp[old]`), клэмп `hp` — в `recalc_stats`.

**Эликсиры (5.3).** Слот `"E"` (`UE01`/`RE01`/`VE01`/`LE01` — лечение, `RE02` — скорость-заглушка). 1 эликсир
 = 1 слот инвентаря. Эффект применяется немедленно при выпивании; выпивается только вне боя (`solver.drink` в
 `free_phase`, не более 1 на бойца за ход). В колоды снаряжения **не попадают** (пропускаются при построении
 `equipment_decks`, сокровищница их не выдаёт); выдаются только торговцем (ассортимент по этажу — 
`data.ELIXIR_QUALITY_BY_FLOOR`). Выбывшие эликсиры исчезают (`collect_trash` их пропускает). `RE02` — 
заглушка: `bonus: {}`, `price: 0`, эффект инициативы в 5.3 не реализован (перенесён в 6.1).

**Колоды снаряжения.** В начале партии создаются 4 колоды по качеству (`U`/`R`/`V`/`L`) из `data.EQUIPMENT`, 
каждая перемешана. Эликсиры (slot `"E"`) в колоды **не попадают** — пропускаются при построении. Выдача в 
сокровищнице тянет из колоды нужного качества (`EQUIPMENT_QUALITY_TABLE`, §6.2); если колода пуста — 
компенсация золотом (§6.2). Выбывшие предметы (смерть, обрезка, остаток раздачи) собираются в `trash` в 
`free_phase` и возвращаются в колоды через `collect_trash` (вставка в случайное место, без перемешивания).

**Цены снаряжения.** `price` в `data.EQUIPMENT` взяты из RULES.md §10 и на этапе 5.1 используются только для 
выбора бота (`rusher` экипирует самое дорогое W/S) и отсева «мусора» (`price: 0`). Абсолютные значения в §10 
прикидочные и не коррелируют строго с ценностью предмета — пересмотр цен запланирован на этап балансировки 
(монте-карло), после завершения механик. У предметов со «сложными свойствами» (пока не реализованы, 6.1) в 
`data.py` стоит `price: 0` — это осознанно, чтобы бот их не продавал; цены из §10 вернутся вместе с 
реализацией свойств. Цены эликсиров (2/6/13/40/6) — актуальны.

**Бонусы и способности (6.0-6.8).** У классов, монстров и предметов — единый формат: `bonus` (числовые 
модификаторы: `hp`, `at`, `df`, `init`, …) и `ability` (список кортежей `(id, *params)` — то, что даёт выбор 
действия). Способности описаны в `data.ABILITIES` (`{"name", "params"}`). `recalc_stats` собирает `ability` из 
класса (`data.CLASSES[level-1]`) и предметов (экипированные W/S + все аксессуары) в плоский список: записи с
одинаковым `id` объединяются (числа после `id` суммируются; разная длина кортежей — `ValueError`); записи,
где хотя бы одно число == 0, отбрасываются (пассивные без чисел — `("ign_df",)` и т.п. — проходят). Level-up
обновляет `ability` автоматически.

Бонусы в бою: урон = `hit + dmg` при попадании (при промахе `dmg` не идёт); `x_att` — X отдельных атак
за раунд, каждая со своим броском и выбором цели; `gpc` — сумма по живым бойцам, прибавляется к золоту за
бой до дележа. Инициатива (`init`): эликсир RE02 даёт временный `init` через `floor_state["active_effects"]`
(«до конца ближайшего следующего боя»: `make_fighter_copy` при входе в бой добавляет `init` к копии и
уменьшает `turns_left`; `tick_active_effects` такие эффекты пропускает).

Способности в бою (6.9): `AbilityState` (в `combat.py`) — состояние одной способности (`id`, `x`,
`r_uses`/`b_uses` — лимиты за раунд/бой, `r_left`/`b_left`, `stock`). Создаётся в `run_combat` при старте
из `ability` участников (`actor["abilities"][id]`), `reset_round` — в начале каждого раунда. `use()`:
`r_left -= 1` всегда, `b_left -= 1` — только при первом применении за раунд.

`stk` (Стойкость): в свою очередь объявить (`kind="stk"`, тратит раунд, `stock += x`); каждое попадание
по носителю при `stock > 0` поглощается (`dmg=0`, `stock -= 1`, `absorbed=True`).

`sprk` (Искра): `kind="sprk"`, `target` — длина `r_uses`, каждая — отдельная искра. Урон = `x × d6 + at`
(игнор DF; `x` = число d6). Если у цели `sprk_imm` — урон 0, `absorbed=True`. 

`heal` (Молитва/Лечение): `kind="heal"`, `target` — длина `r_uses`, цель — **своя** сторона
(боец лечит бойца, монстр — монстра), `+x` HP с клэмпом `max_hp`. Политика `rusher`: лечить, если
есть раненый (`hp < heal_hp_pct * max_hp`), цели — взвешенно по недостатку HP.

`smm` (Призыв): `("smm", ref, r_uses, b_uses)` (клоны `smm+N` при разных `ref`); `ref` — ссылка на монстра:
`(pool, index)` (MONSTERS), `("sp", index)` (SPECIAL_MONSTERS), `("mc", index)` (MIMICS); бойцы класса
(`("warrior", level)` и т.п.) — отложено. Призванный добавляется в `monsters` (или `party` для бойца) со
следующего раунда; если уже в бою (по `source`) — `summoned=False`, `use()` тратится.

`flee` (Побег): `("flee", 1, 1, 1)`; помечает актора `fled=True` (hp не трогается). `fled`-цели не выбираются
решателями и не получают урона/лечения; сбежавший не даёт награды (ни XP, ни золота).

Пассивные способности (`ign_df`, `sprk_imm`, `fatk_imm`, `gb_atk`, `hp_x_n`) — в `actor["passive_ab"]` 
(dict, при старте боя). `ign_df` (первая атака носителя за бой игнорирует DF цели) и `fatk_imm` (первая
атака по носителю за бой игнорируется) — одноразовые: удаляются из `passive_ab` после срабатывания.
`gb_atk` — динамически: +value к атаке монстра-гоблина (`race == "gbl"`), пока в бою есть живой носитель
`gb_atk`. В `action` поле `"target": "b"|"m"` — сторона цели (плеер не гадает по `type`). Метки
сработавших пассивных (`ign_df`/`fatk_imm`/`gb_atk`) попадают в запись `attack` только при срабатывании.
Остальные умения — 6.9+

`run_combat` получает боевые копии (`make_fighter_copy`), оригиналы `party` не мутируются; возвращает 
`(combat_log, changes)` с дельтами `hp_delta`/`xp_delta`/`gold_delta`, `play_one_game` применяет их к `party`.

**Профили бота.** Каждый профиль — отдельный модуль (`rusher.py`/`cautious.py`/`balanced.py`) с классом 
`Profile(Solver)` и настройками-константами в начале файла (`STK_HP_PCT` — порог HP для `stk`, `HEAL_HP_PCT` — 
порог HP для `heal`, доли `max_hp`). Сейчас `bot_*` во всех трёх модулях идентичны; профили отличаются только 
значениями констант (дальше эволюционируют независимо). Неизвестный профиль — `ValueError` в `make_solver`.

**`resolve_tile` предлагает, `bot_*` решают.** `resolve_tile(position, floor_state, party) -> list[Action]` — 
только варианты. `bot_move` — направление, `bot_decide` — выбор `Action`. Не смешивать.

**События.** 20 карт в `data.EVENTS`, колода на этаж (`floor_state["events_deck"]`, без повторов). 
`resolve_tile` тянет карту в `tile["event"]`, проигрывает правила (`play_event_rules`, d6 — здесь), фиксирует 
результат в `tile["event_result"]` и собирает монстров в `tile["monsters"]`. Применение — в `play_one_game` 
через `apply_event` (детерминированно, без повторных бросков). Правило события: `{"select", "condition", 
"effects"}`. `select` — `{"all": True}` / `{"random": True}` / `{"max": field}`; `condition` — дерево 
(`{op: (left, right)}`, `{"d6": (lo, hi)}`, `{"and"/"or"/"not": ...}`); `effects` — объект 
(`gold`/`hp`/`xp`/`turns`/`monster`/`guide`). Длительные эффекты (`turns`) — в 
`floor_state["active_effects"]`, привязаны к бойцу (`target`), тикают в `free_phase` (до `cleanup_dead`). Бой 
из события — через `monster`-эффект (`(pool, index)`; монстры собираются в `resolve_tile`, бой — 
`Action.FIGHT`).

**Сокровищница, найм, торговец (5.3).** Мимик (d6=1 в сокровищнице) -- бой: `resolve_tile` собирает 
`tile["monsters"]` через `build_mimic`, `Action.FIGHT`. Найм в лагере: стартовый предмет класса выдаётся через 
`grant_item`; если карточки уже нет в колоде -- боец нанимается без предмета, + `price` золотом. Торговец: 
`Action.TRADE` (доступен всегда). `bot_trade(party, floor_state)` возвращает список сделок 
`(boiets_idx, code)`: сначала продажи (неэкипированные W/S с `price > 0`), затем покупки эликсиров (по 
`code[1]=="E"`). Для каждого бойца по очереди: sell → buy «на сейчас» (лечение, если есть дефицит `hp`; отсев 
по оверхилу ≤25%; покрывающий → самый дешёвый; иначе самый большой heal; один, даже при полном инвентаре) → 
buy «про запас» (до свободных слотов после sell, от сильных к слабым, с учётом этажа и золота). 
`resolve_trade` идёт строго по списку, при нехватке золота — `trade_no_gold`, при отсутствии предмета — 
`trade_miss`. Эликсиры не продаются; обратный выкуп снаряжения невозможен.

**Последовательность хода:**

1. `free_phase` — тик `active_effects`; `solver.drink` (эликсиры, ≤1 на бойца); `solver.distribute` 
   (перераспределение снаряжения и золота, трупы — источник); `trim_inventories` (обрезка до 6); чистка 
   трупов; level-up; `recalc_stats`; `collect_trash` (возврат выбывших предметов в колоды; эликсиры исчезают). 
   Если команда вымерла — `dead`.
2. `bot_move` — 1 / -1.
3. `resolve_tile` — тянет тайл при необходимости; для лагеря делает 3 броска и пишет в `tile["camp"]`.
4. Смена позиции, `floor_steps += 1`.
5. Монстры собраны в `resolve_tile` (в `tile["monsters"]`); бой — через    `Action.FIGHT`. Перед боем — 
   `make_fighter_copy` (боевые копии бойцов с учётом `active_effects`), затем 
   `run_combat(party_copy, monsters)`.
6. `bot_decide` (если вариантов > 1).
7. Обработка `Action` (`HIRE` / `FIGHT` / `FLEE` / `FORGE` / `SKIP`).
8. Запись шага в лог.
9. Переход на этаж (`FORGE`), `MAX_FLOOR_STEPS`.

**`run_combat(party, monsters, solver, msolver)`** (в `combat.py`) — без `kind`. `party` — **боевые копии** 
(`make_fighter_copy`), `monsters` — боевые экземпляры с полем `source` (`{"type": "monster", ...}` / 
`{"type": "camp", ...}`), по нему плееры различают тип. Решения — через `solver` (бойцы) / `msolver` 
(монстры), `combat_action(state)` на каждую очередь; `_execute_action` исполняет (`attack`/`skip`/`stk`/`sprk`/`heal`), 
цель **не** перевыбирается. Возвращает `(combat_log, changes)`: `changes` — дельты 
`hp_delta`/`xp_delta`/`gold_delta` по порядку `party` (оригиналы не трогаются). Награда — 
`sum(m["xp"])`, `sum(m["gd"])`, делёж между выжившими. Чистка трупов — не здесь, а в `free_phase`.

**Плееры** запускаются через `subprocess.Popen([sys.executable, <script>, ...])`, пути — через 
`os.path.dirname(os.path.abspath(__file__))`. Настройки — в `~/.config/forge-and-die-sim/<player>.json` (без 
дефолтов: нет файла — всё выключено).

**TSV** — таб, `utf-8-sig`; галочки управляют и графиком, и TSV.
## TODO (архитектура, будущее)

- **6.10+** — остальные умения/свойства: `hp_x_n` (HP × число бойцов, механика), `atk_rnd` (атака по
  случайному), `breath` (Пламенное дыхание), внебоевые (`chut`/`mg_v`/`std`/`aura`), события-заглушки
  (§4/§7/§11), «+X к сокровищам/событиям»; `build_from_source` для бойцов класса (`ref` `("warrior", level)` и
  т.п.).
- **Ближний/дальний бой (`ranged`).** Бонус `bonus["ranged"]: true` у участников (монстров — у нескольких;
  бойцов — у оружия: луки, посохи). Обычная атака: участник **без** `ranged` может бить только **ближних** 
  (`ranged=false`), и только если ближних не осталось — дальних; участник **с** `ranged` — любого. Цель —
  чтобы «стеклянную пушку» (мага) не били, пока жив бронированный воин. Реализация — в `_execute_action` /
  `bot_combat_action` (фильтр целей), `ranged` — из `bonus` (снаряжение: `equipped_weapon`). Этап — после 
  6.4/6.5, отдельно.

## Запуск

```bash
# прогон N партий (seed для воспроизводимости)
# --profile rusher|cautious|balanced
python simulator.py --games 1000 --seed 1

# обозреватель прогона; кнопка «Новый…» — запуск simulator.py из интерфейса
python run_player.py

# обозреватель прогона (без аргумента — откроет last_run_dir, если есть)
python run_player.py

# плеер партии / боя — обычно из run_player / game_player
python game_player.py <log_path>
python combat_player.py <log_path> <step_index>
```
