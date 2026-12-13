"""Решатели: кто принимает решения за команду.

   Solver -- интерфейс (шаблон). Движок (simulator.py/combat.py) не знает,
   кто за ним: он зовёт move/decide/distribute/trade/drink/combat_action.

   make_solver(profile) -- фабрика: по строке профиля создаёт нужный Solver.
   Профили: "rusher" | "cautious" | "balanced" (файлы rusher.py/cautious.py/balanced.py,
   в каждом class Profile(Solver) + константы профиля).

   human.py / nn.py -- после 8.0 (реальные реализации)."""

PROFILE_NAMES = ("rusher", "cautious", "balanced")

class Solver:
    """Интерфейс решателя. Движок не знает, кто за ним.
       Все методы вызываются движком; реализации -- в профильных файлах."""

    def move(self, floor_state, party):
        """Куда шагнуть: 1 (вперёд) или -1 (назад).

        Зовёт simulator.play_one_game. Контракт: вернуть допустимое
        направление (см. bot_move про край линии и пустую колоду).
        """
        raise NotImplementedError

    def decide(self, available, party, floor_state, monsters):
        """Выбрать одно Action из списка доступных на текущем тайле.

        Зовёт simulator.play_one_game (когда len(available) > 1).
        available -- list[Action]; monsters -- противники, уже собранные
        в resolve_tile (None, если боя нет).
        """
        raise NotImplementedError

    def distribute(self, party):
        """Перераспределить снаряжение и золото между живыми бойцами.

        Зовёт simulator.free_phase. Трупы -- источник, не получатели.
        Возвращает (events, trash): events -- для лога, trash -- предметы,
        не попавшие никому (для возврата в колоды).
        """
        raise NotImplementedError

    def trade(self, party, floor_state):
        """Выбрать сделки на торговце.

        Зовёт simulator.play_one_game (Action.TRADE). Возвращает список
        (boiets_idx, code); тип сделки -- по code[1] ("E" -- покупка,
        иначе -- продажа). Применяет resolve_trade.
        """
        raise NotImplementedError
    
    def drink(self, party, floor_state):
        """Решить, кто какие эликсиры пьёт в начале хода.

        Зовёт simulator.free_phase (до distribute). Не более 1 эликсира
        на бойца за ход. Возвращает список (boiets_idx, code).
        """
        raise NotImplementedError

    def combat_action(self, state):
        """Одно действие на текущую очередь бойца в бою.

        Зовёт combat.run_combat. state: {"party", "monsters",
        "participants", "round_num", "actor"}. actor = ("b", i).
        Возвращает {"kind": "attack"|"skip"|id умения, "target": [j, ...]}.
        """
        raise NotImplementedError

def make_solver(profile: str):
    """Фабрика Solver по строке профиля.

       profile: "rusher" | "cautious" | "balanced".
       Неизвестный профиль -- ValueError (в т.ч. "human"/"nn": после 8.0).
    """
    if profile not in PROFILE_NAMES:
        raise ValueError(f"Неизвестный профиль: {profile!r}")
    if profile == "rusher":
        from rusher import Profile
    elif profile == "cautious":
        from cautious import Profile
    else:  # balanced
        from balanced import Profile
    return Profile()