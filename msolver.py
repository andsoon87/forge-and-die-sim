"""MSolver: решатель за противников (монстров, обитателей лагерей, мимиков).

Не путать с Solver (solver.py) -- тот за игроков. MSolver -- «ведущий»,
управляет соперниками. Умения (stk/sprk/heal) -- зеркально профилю rusher,
стороны заменены: монстр лечит монстра, бьёт искрами бойцов.
"""
import random
from combat import build_from_source
# ============================================================================================================
# Настройки MSolver (балансировка — здесь).
# ============================================================================================================
# Порог HP для объявления «Стойкости» (доля max_hp).
STK_HP_PCT = 0.9
# Порог HP для лечения (доля max_hp).
HEAL_HP_PCT = 0.6
# ============================================================================================================
# Класс
# ============================================================================================================
class MSolver:
    """Решатель за противников: атака по случайной живой цели + умения
    (stk/sprk/heal)."""

    def combat_action(self, state):
        """Одно действие на текущую очередь монстра.

        state: {"party", "monsters", "participants", "round_num", "actor"}.
        actor = ("m", i) -- чья очередь.
        Возвращает {"kind", "target": [j, ...]}.
        """
        party = state["party"]
        monsters = state["monsters"]
        actor_kind, actor_idx = state["actor"]
        m = monsters[actor_idx]
        # stk: если hp ниже порога и есть запас использований
        st = m.get("abilities", {}).get("stk")
        if st is not None and st.can_use():
            if m["hp"] < m["max_hp"] * STK_HP_PCT:
                return {"kind": "stk", "target": []}
        # sprk: бить искрами, если есть цели без иммунитета
        sp = m.get("abilities", {}).get("sprk")
        if sp is not None and sp.can_use():
            no_imm = [j for j, b in enumerate(party)
                      if b["hp"] > 0 and "sprk_imm" not in b.get("passive_ab", {})]
            if no_imm:
                targets = [random.choice(no_imm) for _ in range(sp.r_uses)]
                return {"kind": "sprk", "target": targets}
        # heal: лечить раненого монстра (hp < HEAL_HP_PCT * max_hp), если есть
        hl = m.get("abilities", {}).get("heal")
        if hl is not None and hl.can_use():
            hurt = [j for j, x in enumerate(monsters)
                    if x["hp"] > 0 and x["hp"] < x["max_hp"] * HEAL_HP_PCT]
            if hurt:
                need = {j: monsters[j]["max_hp"] - monsters[j]["hp"] for j in hurt}
                total_need = sum(need.values())
                targets = []
                for _ in range(hl.r_uses):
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
        # smm: призыв -- первый доступный smm/smm+N, цель ещё не в бою
        for ab_id, st in m.get("abilities", {}).items():
            if ab_id.split("+")[0] != "smm" or not st.can_use():
                continue
            probe = build_from_source(st.x)["source"]
            already = (
                any(x.get("source") == probe for x in party)
                or any(x.get("source") == probe for x in monsters)
            )
            if not already:
                return {"kind": ab_id, "target": []}
        # flee: сбежать, если есть возможность
        fl = m.get("abilities", {}).get("flee")
        if fl is not None and fl.can_use():
            return {"kind": "flee", "target": []}
        # breath: пламенное дыхание (по всем бойцам), если есть возможность
        br = m.get("abilities", {}).get("breath")
        if br is not None and br.can_use():
            return {"kind": "breath", "target": []}
        # attack: обычная атака по случайной живой цели
        alive = [j for j, b in enumerate(party) if b["hp"] > 0]
        if not alive:
            return {"kind": "skip", "target": []}
        x_att = m.get("x_att", 1)
        target = [random.choice(alive) for _ in range(x_att)]
        return {"kind": "attack", "target": target}
# ============================================================================================================
# Фабрика
# ============================================================================================================
def make_msolver() -> MSolver:
    """Фабрика MSolver. Пока один класс -- MSolver."""
    return MSolver()
