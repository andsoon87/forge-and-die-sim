"""Снаряжение: предметы и пересчёт характеристик бойца.

Качество: code[0].U (обычный), R (редкий), V (волшебный), L (легендарный).
Слоты: code[1]. W (оружие), S (броня), A (аксессуар), E (эликсир).
Вынесено из simulator.py. Зависит только от data.py (только читает).
Эликсиры (slot "E") в колоды снаряжения не попадают — только торговец;
выбывшие эликсиры исчезают (collect_trash их пропускает).
"""
import random
import data

# ============================================================
# Доступ к предметам
# ============================================================

def get_equipment(code: str) -> dict:
    """Возвращает запись предмета из data.EQUIPMENT по коду.

    KeyError, если кода нет -- лучше упасть громко, чем молча.
    """
    for item in data.EQUIPMENT:
        if item["code"] == code:
            return item
    raise KeyError(f"Неизвестный код снаряжения: {code!r}")

def get_quality(code: str) -> str:
    """Качество предмета: "U" | "R" | "V" | "L" (первый символ кода)."""
    return code[0]

def get_slot(code: str) -> str:
    """Слот предмета: "W" | "S" | "A" | "E" (второй символ кода)."""
    return code[1]

def is_elixir(code: str) -> bool:
    """Эликсир ли это (slot "E")."""
    return get_slot(code) == "E"

# ============================================================
# Пересчёт характеристик
# ============================================================
def recalc_stats(boiets: dict) -> None:
    """Пересчитывает at/df/max_hp/init/dmg/x_att/gpc/trs/evn/inv
       бойца с учётом снаряжения.

       База -- data.CLASSES[class][level-1]["bonus"].
       Бонусы: equipped_weapon + equipped_armor + все аксессуары
       (slot=="A") из inventory. Неэкипированные W/S в inventory
       бонусов не дают. hp клэмпится вниз по новому max_hp (не лечит).
       
       Эликсиры (slot "E") в recalc_stats не участвуют (эффект разовый).
    """
    level_data = data.CLASSES[boiets["class"]][boiets["level"] - 1]
    base_bonus = level_data["bonus"]
    at = base_bonus.get("at", 0)       # бонус атаки
    df = base_bonus.get("df", 0)       # бонус защиты
    max_hp = base_bonus.get("hp", 0)   # бонус здоровья
    init = base_bonus.get("init", 0)   # бонус инициативы
    dmg = base_bonus.get("dmg", 0)     # бонус урона
    x_att = base_bonus.get("x_att", 1) # число атак за раунд
    gpc = base_bonus.get("gpc", 0)     # бонус золота за бой
    trs = base_bonus.get("trs", 0)     # бонус к сокровищам
    evn = base_bonus.get("evn", 0)     # бонус к событиям
    inv = base_bonus.get("inv", 0)     # бонус к размеру инвентаря

    codes = []
    if boiets.get("equipped_weapon"):
        codes.append(boiets["equipped_weapon"])
    if boiets.get("equipped_armor"):
        codes.append(boiets["equipped_armor"])
    for code in boiets["inventory"]:
        item = get_equipment(code)
        if code not in codes and item["code"][1] == "A":  # слот "A" аксессуар
            codes.append(code)

    for code in codes:
        bonus = get_equipment(code)["bonus"]
        at += bonus.get("at", 0)
        df += bonus.get("df", 0)
        max_hp += bonus.get("hp", 0)
        init += bonus.get("init", 0)
        dmg += bonus.get("dmg", 0)
        x_att += bonus.get("x_att", 0)
        gpc += bonus.get("gpc", 0)
        trs += bonus.get("trs", 0)
        evn += bonus.get("evn", 0)
        inv += bonus.get("inv", 0)

    boiets["at"] = at
    boiets["df"] = df
    boiets["max_hp"] = max_hp
    
    # если бонус есть -- добавляем его бойцу.
    # если бонуса нет -- не храним его.
    if init != 0:
        boiets["init"] = init
    elif "init" in boiets:
        del boiets["init"]
    if dmg != 0:
        boiets["dmg"] = dmg
    elif "dmg" in boiets:
        del boiets["dmg"]
    if x_att != 1: # по умолчанию у всех 1 атака
        boiets["x_att"] = x_att
    elif "x_att" in boiets:
        del boiets["x_att"]
    if gpc != 0:
        boiets["gpc"] = gpc
    elif "gpc" in boiets:
        del boiets["gpc"]
    if trs != 0:
        boiets["trs"] = trs
    elif "trs" in boiets:
        del boiets["trs"]
    if evn != 0:
        boiets["evn"] = evn
    elif "evn" in boiets:
        del boiets["evn"]
    if inv != 0:
        boiets["inv"] = inv
    elif "inv" in boiets:
        del boiets["inv"]

    if boiets["hp"] > max_hp:
        boiets["hp"] = max_hp
    # способности: класс + предметы (те же codes, что для bonus).
    # (а) ability_sources -- плоский список кортежей из всех источников;
    # (б) объединение по ab_id -- числовые параметры складываются, если нечисловые;
    #     (ссылки и т.п.) совпадают по позициям. При конфликте нечисловых --
    #     клон ab_id+"+2", "+3", ... (символ "+" в исходном ab_id запрещён).
    #     Длины кортежей с одинаковым ab_id должны совпадать (иначе ValueError).
    #     Если в одной позиции число, а в другой не число -- ValueError.
    # (в) в boiets["ability"] добвляются записи из abl_list, кроме тех,
    #     где хотя бы одно число == 0 (нечисловые не проверяются);
    # --- a ---
    ability_sources = list(level_data["ability"])
    for code in codes:
        ability_sources.extend(get_equipment(code).get("ability", []))
    # --- б ---
    abl_list = []          # [(ab_id, [n1, n2, ...]), ...] в порядке появления
    for ab in ability_sources:
        ab_id = ab[0]
        nums = ab[1:]
        if "+" in ab_id:
            raise ValueError(
                f"recalc_stats: '+' в ab_id запрещён: {ab_id!r}")
        # ищем совпадение среди записей с тем же базовым id
        matched = None
        for i, (eid, enums) in enumerate(abl_list):
            if eid.split("+")[0] != ab_id:
                continue
            if len(enums) != len(nums):
                raise ValueError(
                    f"recalc_stats: разная длина параметров у {ab_id!r}: "
                    f"{len(enums)} и {len(nums)}")
            ok = True
            for k, (a, b) in enumerate(zip(enums, nums)):
                a_num = isinstance(a, (int, float))
                b_num = isinstance(b, (int, float))
                if a_num != b_num:
                    raise ValueError(
                        f"recalc_stats: несовместимые параметры у {ab_id!r} "
                        f"в позиции {k}: {a!r} и {b!r}")
                if not a_num and a != b:
                    ok = False
                    break
            if ok:
                matched = i
                break
        if matched is not None:
            # складываем числа в найденную запись
            _, enums = abl_list[matched]
            for k, n in enumerate(nums):
                if isinstance(n, (int, float)):
                    enums[k] += n
        else:
            # новая запись: ab_id, если свободен; иначе ab_id+"+2", ...
            new_id = ab_id
            if any(eid.split("+")[0] == ab_id for eid, _ in abl_list):
                k = 2
                while any(eid == f"{ab_id}+{k}" for eid, _ in abl_list):
                    k += 1
                new_id = f"{ab_id}+{k}"
            abl_list.append((new_id, list(nums)))
    # --- в ---
    boiets["ability"] = [
        (ab_id, *nums) for ab_id, nums in abl_list
        if all(not isinstance(n, (int, float)) or n > 0 for n in nums)
    ]
# ============================================================
# Выдача и возврат предметов (колоды по качеству)
# ============================================================
def grant_item(boiets: dict, code: str, equipment_decks: dict) -> bool:
    """Выдаёт предмет бойцу: убирает из колоды, кладёт в inventory.

    Эликсиры (slot "E") в колодах не лежат: кладём напрямую в inventory,
    колоду не трогаем. Для остальных -- remove из колоды качества.
    Экипировку не трогает (её разрулит bot_distribute в free_phase).
    Возвращает True, если выдано; False -- если карточки не было в колоде
    (только для не-эликсиров).
    """
    if is_elixir(code):
        boiets["inventory"].append(code)
        return True
    deck = equipment_decks[get_quality(code)]
    if code not in deck:
        return False
    deck.remove(code)
    boiets["inventory"].append(code)
    return True

def collect_trash(trash: list, equipment_decks: dict) -> None:
    """Возвращает выбывшие предметы в колоды по качеству.

    Эликсиры (slot "E") не возвращаются: расходник, исчезает.
    Не перемешивает: каждый код вставляется в случайное место колоды
    (включая начало и конец), что эквивалентно «подмешать карту».
    """
    for code in trash:
        if is_elixir(code):
            continue
        deck = equipment_decks[get_quality(code)]
        deck.insert(random.randint(0, len(deck)), code)
    trash.clear()

def trim_inventories(party: list) -> tuple:
    """Обрезает inventory до 6 + inv у всех в party (живых и трупов).

    Перед обрезкой проверяет, что ни один не-эликсир не встречается
    в inventory дважды (сумма inventory по всем бойцам party).
    Эликсиры (slot "E") -- расходник, им повторяться можно.
    Дубликат -- ValueError (ошибка состояния, а не правил).
    
    Возвращает (events, trash): trash -- обрезанные предметы (для колод).
    Эликсиры, попавшие в trash, дальше выбросит collect_trash.
    """
    events = []
    trash = []
    # проверка уникальности не-эликсиров в inventory (по всей party)
    seen = {}
    for b in party:
        for code in b["inventory"]:
            if is_elixir(code):
                continue
            if code in seen:
                raise ValueError(
                    f"trim_inventories: дубликат предмета {code!r} "
                    f"(у {seen[code]} и у {b['class']})")
            seen[code] = b["class"]    
    # обрезка инвентарей
    for b in party:
        limit = 6 + b.get("inv", 0)
        if len(b["inventory"]) > limit:
            dropped = b["inventory"][limit:]
            b["inventory"] = b["inventory"][:limit]
            events.append({"event": "trim", "class": b["class"],
                           "dropped": list(dropped)})
            trash.extend(dropped)
    return events, trash

# ============================================================
# Сокровищница
# ============================================================
def _roll_quality(floor_index: int, d6: int) -> str:
    """Качество предмета в сокровищнице (RULES.md §6.2).

    Возвращает "U"/"R"/"V"/"L" по таблице data.EQUIPMENT_QUALITY_TABLE.
    """
    return data.EQUIPMENT_QUALITY_TABLE[d6 - 1][floor_index]

def resolve_treasure(tile: dict, floor_state: dict, equipment_decks: dict, party: list) -> None:
    """Бросает d6 (§6.1) и фиксирует результат в tile["treasure"].

    kind: "gold" | "equipment" | "mimic".
    d6 4-6 -- карта снаряжения: сначала качество (§6.2), затем тянем из
    колоды качества. Если колода пуста -- компенсация золотом (d6=2-3).
    Эликсиры в колоды не попадают, поэтому сокровищница их не выдаёт.
    """
    fi = floor_state["floor_index"]
    trs_sum = sum(b.get("trs", 0) for b in party)
    d6 = max(1, min(6, random.randint(1, 6) + trs_sum))
    if d6 == 1:
        tile["treasure"] = {"kind": "mimic"}
        return
    if d6 <= 3:
        tile["treasure"] = {"kind": "gold", "amount": [3, 6, 12, 24][fi]}
        return
    # d6 4-6: карта снаряжения -- сначала качество (§6.2)
    quality_d6 = random.randint(1, 6)
    quality = _roll_quality(fi, quality_d6)
    deck = equipment_decks[quality]
    if not deck:
        # колода качества пуста -- компенсация золотом (d6=2-3)
        tile["treasure"] = {"kind": "gold", "amount": [3, 6, 12, 24][fi],
                            "note": "deck_empty"}
        return
    code = random.choice(deck)          # выбрать, НЕ забирать (заберёт grant_item)
    if d6 == 6:
        tile["treasure"] = {"kind": "equipment", "code": code,
                            "gold": [3, 6, 12, 24][fi]}
    else:
        tile["treasure"] = {"kind": "equipment", "code": code}

# ============================================================
# Торговец
# ============================================================
def resolve_trade(party: list, deals: list) -> list:
    """Применяет сделки на торговце.

    Сделка (boiets_idx, code). Тип определяется по code[1]:
      - "E": покупка. Списывает price у бойца, кладёт эликсир в inventory.
             Если золота не хватает -- отказ (trade_no_gold), сделка
             не применяется.
      - иначе: продажа. Удаляет code из inventory, начисляет price.
             Если code нет в inventory -- отказ (trade_miss).

    resolve_trade идёт строго по списку, не переупорядочивает.
    Возвращает events для лога.
    """
    events = []
    for idx, code in deals:
        if idx >= len(party):
            continue
        b = party[idx]
        price = get_equipment(code)["price"]
        if is_elixir(code):
            # покупка
            if b["gold"] < price:
                events.append({"event": "trade_no_gold", "class": b["class"],
                               "code": code, "price": price})
                continue
            b["gold"] -= price
            b["inventory"].append(code)
            events.append({"event": "trade_buy", "class": b["class"],
                           "code": code, "price": price})
        else:
            # продажа
            if code in b["inventory"]:
                b["inventory"].remove(code)
                b["gold"] += price
                events.append({"event": "trade_sell", "class": b["class"],
                               "code": code, "price": price})
            else:
                events.append({"event": "trade_miss", "class": b["class"],
                               "code": code})
    return events