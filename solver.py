"""Бот: стратегии принятия решений (реализация Solver).

Сюда переехали bot_move/bot_decide/bot_distribute/bot_trade и их хелперы
из simulator.py. Логика не менялась.
"""
import random

import data
from equipment import get_equipment, get_slot, get_quality, is_elixir
from solvers import Solver


# ============================================================
# Настройки профилей бота (балансировка — здесь).
# ============================================================
# stk_hp_pct -- порог HP для объявления «Стойкости» (доля max_hp).
PROFILES = {
    "rusher":   {"stk_hp_pct": 0.9, "heal_hp_pct": 0.6},
    "cautious": {"stk_hp_pct": 0.7, "heal_hp_pct": 0.6},
}
# ============================================================
# BotSolver -- обёртка над свободными bot_* функциями
# ============================================================
class BotSolver(Solver):
    """Решатель-бот. profile -- стиль ("rusher"/"cautious"/...)."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ValueError(f"Неизвестный профиль: {profile!r}")
        self.profile = profile

    def move(self, floor_state, party):
        return bot_move(floor_state, party, self.profile)

    def decide(self, available, party, floor_state, monsters):
        return bot_decide(available, party, floor_state, self.profile, monsters)

    def distribute(self, party):
        return bot_distribute(party, self.profile)

    def trade(self, party, floor_state):
        return bot_trade(party, floor_state, self.profile)
    
    def drink(self, party, floor_state):
        return bot_drink(party, floor_state, self.profile)

    def combat_action(self, state):
        return bot_combat_action(state, self.profile)

# ============================================================
# Утилиты
# ============================================================
def _item_value(code: str) -> int:
    """Ключ сортировки: W/S ценятся вдвое (приоритет экипировки)."""
    item = get_equipment(code)
    return item["price"] * 2 if get_slot(code) in ("W", "S") else item["price"]

def _fits_class(code: str, boiets: dict) -> bool:
    """Подходит ли предмет бойцу по классу (None -- всем)."""
    item = get_equipment(code)
    return item["class"] is None or item["class"] == boiets["class"]

def _heal_amount(code: str) -> int:
    """Сколько HP лечит эликсир (0 для не-лечебных и заглушек)."""
    return get_equipment(code)["bonus"].get("hp", 0)

def _available_elixirs(floor_state: dict) -> list:
    """Эликсиры, доступные у торговца на текущем этаже (по качеству)."""
    fi = floor_state["floor_index"]
    qualities = data.ELIXIR_QUALITY_BY_FLOOR[fi]
    result = []
    for item in data.EQUIPMENT:
        code = item["code"]
        if is_elixir(code) and get_quality(code) in qualities:
            result.append(code)
    return result

# ============================================================
# Функции-стратегии, Решения бота (перенесены из simulator.py)
# ============================================================
def bot_move(floor_state: dict, party: list, profile: str) -> int:
    """Решает, куда шагнуть: 1 (вперёд) или -1 (назад).

    Учитывает край линии и пустую колоду:
      - position == 0                           → только 1;
      - position == len(tiles)-1 и колода пуста → только -1 («стена» впереди);
      - иначе -- по профилю.

    Rusher: всегда 1, если может, иначе -1.
    Неизвестный профиль: случайный выбор из допустимых.
    """
    position = floor_state["position"]
    can_forward = not (
        position == len(floor_state["tiles"]) - 1
        and not floor_state["tiles_deck"]
    )
    can_back = position > 0

    if not can_forward and not can_back:
        # вырожденный случай: некуда идти (не должно случаться)
        return 0

    if profile == "rusher":
        if can_forward:
            return 1
        return -1

    # неизвестный профиль -- случайный выбор из допустимых
    options = []
    if can_forward:
        options.append(1)
    if can_back:
        options.append(-1)
    return random.choice(options)
# ------------------------------------------------------------
def bot_decide(available: list, party: list, floor_state: dict, profile: str, monsters: list) -> int:
    """Выбирает одно Action из списка доступных по профилю.
    available -- варианты на текущем тайле (len > 1; при len == 1 не вызывается).
    monsters  -- противники, вытянутые до решения (None, если боя нет).

    Rusher: HIRE > FORGE > FIGHT > SKIP > FLEE.
    Неизвестный профиль: случайное действие из доступных.
    """
    if profile == "rusher":
        if data.Action.HIRE in available:
            return data.Action.HIRE
        if data.Action.FORGE in available:
            return data.Action.FORGE
        if data.Action.FIGHT in available:
            return data.Action.FIGHT
        if data.Action.SKIP in available:
            return data.Action.SKIP
        if data.Action.FLEE in available:
            return data.Action.FLEE
        # страховка: не должно случаться, если available не пуст
        return available[0]

    # по умолчанию -- первый вариант
    return random.choice(available)
# ------------------------------------------------------------
def bot_drink(party: list, floor_state: dict, profile: str) -> list:
    """Решает, кто какие эликсиры пьёт в начале хода (до distribute).

    За ход боец пьёт не более 1 эликсира (RULES.md §10.5).
    Приоритет: лечение (если есть подходящий), иначе -- скорость (RE02).
    Лечение: берём эликсир, который не оверхилит >25% дефицита
    (heal <= dhp*1.25); предпочитаем покрывающий (heal >= dhp),
    из покрывающих -- самый дешёвый; если покрывающих нет --
    самый большой heal.

    Возвращает список (boiets_idx, code).
    """
    decisions = []
    for idx, b in enumerate(party):
        if b["hp"] <= 0:
            continue
        dhp = b["max_hp"] - b["hp"]
        chosen = None
        
        if dhp > 0:
            # кандидаты-лечебные в inventory бойца
            candidates = []
            for code in b["inventory"]:
                if not is_elixir(code):
                    continue
                heal = _heal_amount(code)
                if heal <= 0:
                    continue
                candidates.append((code, heal))
            # отсев по оверхилу <= 25%
            candidates = [(c, h) for c, h in candidates if h <= dhp * 1.25]
            if candidates:
                # покрывающие -> самый дешёвый; иначе самый большой heal
                covering = [(c, h) for c, h in candidates if h >= dhp]
                if covering:
                    chosen, _ = min(covering,
                                    key=lambda t: get_equipment(t[0])["price"])
                else:
                    chosen, _ = max(candidates, key=lambda t: t[1])
        if chosen is None:
            # лечение не выбрано -- пробуем RE02 (init-эликсир)
            for code in b["inventory"]:
                if is_elixir(code) and get_equipment(code)["bonus"].get("init"):
                    chosen = code
                    break
        if chosen is not None:
            decisions.append((idx, chosen))
    return decisions
# ------------------------------------------------------------
def bot_trade(party: list, floor_state: dict, profile: str) -> list:
    """Выбирает сделки на торговце.
       
       Сделка -- (boiets_idx, code). Тип по code[1] (см. resolve_trade):
        - "E": покупка эликсира;
        - иначе: продажа снаряжения.

       Для каждого живого бойца по очереди:
        1. sell -- неэкипированные W/S с price > 0 (эликсиры не продаём);
           estimated_gold растёт на price проданного.
        2. free_slots = свободные слоты после sell;
        3. buy "на сейчас" -- если dhp > 0 и есть подходящий эликсир
           (dhp = max_hp - hp; отсев по оверхилу <= 25%; покрывающий -> самый дешёвый;
           иначе самый большой heal). Один, даже при free_slots == 0.
           estimated_gold уменьшается на price.
        4. buy "про запас" -- до free_slots штук, максимальный heal/слот
           (все эликсиры 1 слот), с учётом этажа и estimated_gold.
           estimated_gold уменьшается на price каждой покупки.
           RE02 не покупаем.
       
       resolve_trade идёт строго по списку; estimated_gold -- оценка бота,
       чтобы не заказывать сделок на сумму больше реальной.
       Возвращает список сделок в порядке применения (от sell до buy).
       Мусор (price == 0) не трогаем -- его срежет trim_inventories, а в сортировке он и так в конце.
    """
    deals = []
    available = _available_elixirs(floor_state)
    # лечебные эликсиры, доступные на этаже (heal > 0)
    heal_elixirs = [c for c in available if _heal_amount(c) > 0]
    
    for idx, b in enumerate(party):
        if b["hp"] <= 0:
            continue
        estimated_gold = b["gold"]
        # 1. sell
        sold = []
        for code in b["inventory"]:
            if get_slot(code) not in ("W", "S"):
                continue
            if code == b["equipped_weapon"] or code == b["equipped_armor"]:
                continue
            if get_equipment(code)["price"] <= 0:
                continue
            sold.append(code)
            deals.append((idx, code))
            estimated_gold += get_equipment(code)["price"]
        # 2. свободные слоты после sell
        free_slots = 6 - (len(b["inventory"]) - len(sold))
        # 3. buy "на сейчас"
        bought_now_heal = False
        dhp = b["max_hp"] - b["hp"]
        if dhp > 0 and heal_elixirs:
            candidates = [(c, _heal_amount(c)) for c in heal_elixirs]
            candidates = [(c, h) for c, h in candidates if h <= dhp * 1.25]
            if candidates:
                covering = [(c, h) for c, h in candidates if h >= dhp]
                if covering:
                    code, _ = min(covering,
                                  key=lambda t: get_equipment(t[0])["price"])
                else:
                    code, _ = max(candidates, key=lambda t: t[1])
                price = get_equipment(code)["price"]
                if estimated_gold >= price:
                    deals.append((idx, code))
                    estimated_gold -= price
                    bought_now_heal = True
                    # "на сейчас" слоты не тратит, можно купить сверх лимита       
        # 4. buy "про запас" -- до free_slots, по убыванию heal
        if free_slots > 0 and heal_elixirs:
            # максимум heal на 1 слот: все эликсиры 1 слот -> просто heal desc
            stock = sorted(heal_elixirs,
                           key=lambda c: _heal_amount(c), reverse=True)
            # сначала самые сильные; покупаем пока есть слоты и золото
            for code in stock:
                if free_slots <= 0:
                    break
                price = get_equipment(code)["price"]
                while free_slots > 0 and estimated_gold >= price:
                    deals.append((idx, code))
                    estimated_gold -= price
                    free_slots -= 1
        # 5. buy "на сейчас" RE02 -- если лечение "на сейчас" не куплено
        #    и после всех покупок остались деньги; один, сверх лимита.
        if not bought_now_heal:
            init_elixirs = [c for c in available
                            if _heal_amount(c) == 0
                            and get_equipment(c)["bonus"].get("init")]
            if init_elixirs:
                # самый дорогой/сильный из доступных (обычно RE02)
                code = max(init_elixirs,
                           key=lambda c: get_equipment(c)["bonus"].get("init", 0))
                price = get_equipment(code)["price"]
                if estimated_gold > price:
                    deals.append((idx, code))
                    estimated_gold -= price
    return deals
# ------------------------------------------------------------
def bot_distribute(party: list, profile: str) -> tuple:
    """Перераспределяет снаряжение и золото между живыми бойцами.

    Трупы -- источник (их inventory/gold идут в общий котёл), но не получатели.
    Ценность для сортировки: price*2 для W/S, price для A.
    Экипировка по кругу: первый подходящий (класс + свободный слот W/S).
    Остаток -- по свободным местам (лимит 6).
    Золото -- поровну живым, остаток лидеру (первый живой).

    В лог пишутся только реальные изменения (before/after по каждому бойцу).
    Возвращает (events, trash): trash -- предметы, не попавшие никому
    (остаток pool), для возврата в колоды.
    """
    events = []
    trash = []
    alive = [b for b in party if b["hp"] > 0]
    if not alive:
        return events, trash

    # Снимок "до" (по индексам в party; внутри функции party не меняется)
    before = []
    for b in party:
        before.append({
            "inventory": list(b["inventory"]),
            "equipped_weapon": b["equipped_weapon"],
            "equipped_armor": b["equipped_armor"],
            "gold": b["gold"],
        })

    # 1. Сбор
    pool = []
    for b in party:
        pool.extend(b["inventory"])
        b["inventory"] = []
        b["equipped_weapon"] = None
        b["equipped_armor"] = None

    # 2. Сортировка
    pool.sort(key=lambda c: (_item_value(c), c), reverse=True)

    # 3. Экипировка по кругу
    while True:
        taken_this_round = False
        for b in alive:
            for i, code in enumerate(pool):
                if not _fits_class(code, b):
                    continue
                slot = code[1]
                if slot == "W" and b["equipped_weapon"] is not None:
                    continue
                if slot == "S" and b["equipped_armor"] is not None:
                    continue
                pool.pop(i)
                b["inventory"].append(code)
                if slot == "W":
                    b["equipped_weapon"] = code
                elif slot == "S":
                    b["equipped_armor"] = code
                taken_this_round = True
                break
        if not taken_this_round:
            break

    # 4. Остаток -- по свободным местам (лимит 6), по кругу
    if pool:
        while pool:
            moved = False
            for b in alive:
                if not pool:
                    break
                if len(b["inventory"]) < 6:
                    b["inventory"].append(pool.pop(0))
                    moved = True
            if not moved:
                break   # все инвентари полны -- остаток в trash

    # Остаток pool -- в trash (возврат в колоды)
    trash.extend(pool)

    # 5. Золото
    total_gold = sum(b["gold"] for b in party)
    for b in party:
        b["gold"] = 0
    share = total_gold // len(alive)
    remainder = total_gold - share * len(alive)
    for b in alive:
        b["gold"] = share
    alive[0]["gold"] += remainder

    # 6. Дифф "до/после" -- только реальные изменения, трупы пропускаем
    for idx, b in enumerate(party):
        if b["hp"] <= 0:
            continue                          # труп: его добро ушло, видно у получателей
        bef = before[idx]
        # инвентарь
        if bef["inventory"] != b["inventory"]:
            events.append({"event": "loot", "class": b["class"],
                           "before": bef["inventory"], "after": list(b["inventory"])})
        # экипировка -- только изменившиеся поля
        eq = {}
        if bef["equipped_weapon"] != b["equipped_weapon"]:
            eq["weapon"] = {"before": bef["equipped_weapon"],
                            "after": b["equipped_weapon"]}
        if bef["equipped_armor"] != b["equipped_armor"]:
            eq["armor"] = {"before": bef["equipped_armor"],
                           "after": b["equipped_armor"]}
        if eq:
            events.append({"event": "equip", "class": b["class"], **eq})
        # золото
        if bef["gold"] != b["gold"]:
            events.append({"event": "gold", "class": b["class"],
                           "before": bef["gold"], "after": b["gold"]})

    return events, trash
# ------------------------------------------------------------
def bot_combat_action(state: dict, profile: str) -> dict:
    """Одно боевое действие бойца (6.2: только обычная атака).

    state: {"party", "monsters", "participants", "round_num", "actor"}.
    actor = ("b", i) -- чья очередь.
    Возвращает {"kind": "attack", "target": [j, ...]}.
    x_att -- длина target = x_att, цели случайные (6.2; умная логика -- 6.3+).
    """
    party = state["party"]
    monsters = state["monsters"]
    _, actor_idx = state["actor"]
    b = party[actor_idx]
    # stk: если hp ниже порога профиля и есть запас использований
    st = b.get("abilities", {}).get("stk")
    if st is not None and st.can_use():
        if b["hp"] < b["max_hp"] * PROFILES[profile]["stk_hp_pct"]:
            return {"kind": "stk", "target": []}
    # sprk: маг бьёт искрами, если есть цели без иммунитета
    sp = b.get("abilities", {}).get("sprk")
    if sp is not None and sp.can_use():
        no_imm = [j for j, m in enumerate(monsters)
                  if m["hp"] > 0 and "sprk_imm" not in m.get("passive_ab", {})]
        if no_imm:
            targets = [random.choice(no_imm) for _ in range(sp.r_uses)]
            return {"kind": "sprk", "target": targets}
    # heal: лечить раненого (hp < heal_hp_pct * max_hp), если есть
    hl = b.get("abilities", {}).get("heal")
    if hl is not None and hl.can_use():
        hurt = [j for j, x in enumerate(party)
                if x["hp"] > 0 and x["hp"] < x["max_hp"] * PROFILES[profile]["heal_hp_pct"]]
        if hurt:
            # пропорционально недостатку hp (max_hp - hp); целые, могут повторяться
            need = {j: party[j]["max_hp"] - party[j]["hp"] for j in hurt}
            total_need = sum(need.values())
            targets = []
            for _ in range(hl.r_uses):
                # взвешенный случайный выбор пропорционально need
                r = random.uniform(0, total_need)
                acc = 0
                pick = hurt[-1]
                for j in hurt:
                    acc += need[j]
                    if r <= acc:
                        pick = j
                        break
                targets.append(pick)
            return {"kind": "heal", "target": targets}    
    # attack: проверка на наличие целей
    alive = [j for j, m in enumerate(monsters) if m["hp"] > 0]
    if not alive:
        return {"kind": "skip", "target": []}
    x_att = b.get("x_att", 1)
    target = [random.choice(alive) for _ in range(x_att)]
    return {"kind": "attack", "target": target}