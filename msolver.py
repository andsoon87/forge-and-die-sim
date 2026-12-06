"""MSolver: решатель за противников (монстров, обитателей лагерей, мимиков).

Не путать с Solver (solver.py) -- тот за игроков. MSolver -- «ведущий»,
управляет соперниками. В 6.2 -- только случайный выбор цели/действия
(поведение как в 6.1), без умений.
"""
import random


class MSolver:
    """Интерфейс решателя за противников."""

    def combat_action(self, state):
        """Одно действие на текущую очередь монстра.

        state: {"party", "monsters", "participants", "round_num", "actor"}.
        actor = ("m", i) -- чья очередь.
        Возвращает {"kind", "target": [j, ...]}.
        """
        raise NotImplementedError


class RandomMSolver(MSolver):
    """Случайный MSolver: всегда обычная атака по случайной живой цели."""

    def combat_action(self, state):
        party = state["party"]
        monsters = state["monsters"]
        actor_kind, actor_idx = state["actor"]
        m = monsters[actor_idx]
        # живые бойцы
        alive = [j for j, b in enumerate(party) if b["hp"] > 0]
        if not alive:
            return {"kind": "skip", "target": []}
        x_att = m.get("x_att", 1)
        # для x_att -- каждая атака своя случайная цель
        target = [random.choice(alive) for _ in range(x_att)]
        return {"kind": "attack", "target": target}


def make_msolver(kind: str = "random") -> MSolver:
    """Фабрика MSolver. Пока только 'random'."""
    if kind == "random":
        return RandomMSolver()
    raise ValueError(f"Неизвестный msolver kind: {kind!r}")
