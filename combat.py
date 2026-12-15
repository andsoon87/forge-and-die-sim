"""Бой Forge & Die II: раунды, инициатива, атаки, награда.

Вынесено из simulator.py (6.0b). Пока -- чистый перенос, поведение
не менялось. Дальше (6.1+) сюда приедут урон/атаки/лечение/искра/стойкость.
"""
import random
import config

# ============================================================
# Классы
# ============================================================
class AbilityState:
    """Состояние одной способности участника боя.

    Универсально для stk/sprk/heal/...:
      id      -- "stk" | "sprk" | "heal" | ...
      x       -- множитель (abs/dice/amount)
      r_uses  -- использований за раунд (лимит)
      b_uses  -- использований за бой (лимит)
      r_left  -- осталось за раунд (сброс в начале раунда)
      b_left  -- осталось за бой
      stock   -- накопленное (abs_left для stk; для sprk/heal не используется)
    """

    def __init__(self, ability_id: str, x, r_uses, b_uses):
        self.id = ability_id
        self.x = x
        self.r_uses = r_uses
        self.b_uses = b_uses
        self.r_left = r_uses
        self.b_left = b_uses
        self.stock = 0

    def can_use(self) -> bool:
        return self.r_left > 0 and self.b_left > 0

    def use(self) -> None:
        """Применение: r_left -= 1 всегда; b_left -= 1 -- только при первом
           применении за раунд. Для stk -- накапливает stock.
        """
        if self.r_left == self.r_uses:
            self.b_left -= 1
        self.r_left -= 1
        if self.id == "stk":
            self.stock += self.x

    def reset_round(self) -> None:
        self.r_left = self.r_uses
# ============================================================
# Утилиты
# ============================================================
def roll_d6() -> int:
    """Бросок d6 (дубль simulator.roll_d6 -- чтобы не было циклического импорта)."""
    return random.randint(1, 6)
# ============================================================
# Действие в бою
# ============================================================
def _execute_action(action: dict, actor: tuple,
                    party: list, monsters: list) -> list:
    """Исполняет решение combat_action. Возвращает список round_actions.

    action = {"kind": "attack"|"skip"|..., "target": [j, ...]}.
    В 6.2 реализован только "attack" и "skip"; "stk"/"sprk"/"heal" -- ValueError.
    Цель НЕ перевыбирается и не проверяется на живость: выбрал труп --
    бьёт труп (в лог). Это ответственность решателя.
    """
    kind, idx = actor
    action_kind = action.get("kind", "attack")
    targets = action.get("target", [])
    
    # атаковать
    if action_kind == "attack":
        results = []
        if kind == "b":
            actor_obj = party[idx]
            if len(targets) != actor_obj.get("x_att", 1):
                raise ValueError(
                    f"combat_action: len(target)={len(targets)} != x_att="
                    f"{actor_obj.get('x_att', 1)}")
            for target_j in targets:
                if target_j >= len(monsters):
                    raise ValueError(f"target {target_j} вне monsters")
                target = monsters[target_j]
                roll = roll_d6()
                # ign_df: первая атака носителя за бой игнорирует DF цели
                ign_df = actor_obj.get("passive_ab", {}).pop("ign_df", None) is not None
                def_df = 0 if ign_df else target["df"]
                hit = roll + actor_obj["at"] - def_df
                absorbed = False
                fatk_imm_used = False
                dmg = 0
                if hit > 0:
                    st = target.get("abilities", {}).get("stk")
                    # fatk_imm: первая атака по носителю за бой игнорируется                    
                    if target.get("passive_ab", {}).pop("fatk_imm", None) is not None:
                        absorbed = True
                        fatk_imm_used = True
                    # stk: проверка на поглощение урона
                    elif st is not None and st.stock > 0:
                        st.stock -= 1
                        absorbed = True
                    else:
                        dmg = max(0, hit + actor_obj.get("dmg", 0))                
                target["hp"] = max(0, target["hp"] - dmg)
                res = {
                    "type": "attack", "actor": "b", "actor_index": idx,
                    "target": "m", "target_index": target_j, "roll": roll,
                    "damage": dmg, "absorbed": absorbed,
                }
                if ign_df:
                    res["ign_df"] = True
                if fatk_imm_used:
                    res["fatk_imm"] = True
                results.append(res)
        else:
            actor_obj = monsters[idx]
            if len(targets) != actor_obj.get("x_att", 1):
                raise ValueError(
                    f"combat_action: len(target)={len(targets)} != x_att="
                    f"{actor_obj.get('x_att', 1)}")
            for target_idx in targets:
                if target_idx >= len(party):
                    raise ValueError(f"target {target_idx} вне party")
                target = party[target_idx]
                roll = roll_d6()
                # ign_df: первая атака носителя за бой игнорирует DF цели
                ign_df = actor_obj.get("passive_ab", {}).pop("ign_df", None) is not None
                def_df = 0 if ign_df else target["df"]
                atk_at = actor_obj["at"]
                # gb_atk: +value к атаке гоблина, пока в бою есть живой носитель gb_atk
                atk_gb =0
                if actor_obj.get("race") == "gbl":
                    for other in monsters:
                        if other["hp"] <= 0:
                            continue
                        gb = other.get("passive_ab", {}).get("gb_atk")
                        if gb is not None:
                            atk_gb += gb[0]
                            break
                hit = roll + atk_at + atk_gb - def_df
                absorbed = False
                fatk_imm_used = False
                dmg = 0
                if hit > 0:
                    st = target.get("abilities", {}).get("stk")
                    # fatk_imm: первая атака по носителю за бой игнорируется
                    if target.get("passive_ab", {}).pop("fatk_imm", None) is not None:
                        absorbed = True
                        fatk_imm_used = True
                    # stk: проверка на поглощение урона                    
                    if st is not None and st.stock > 0:
                        st.stock -= 1
                        absorbed = True
                    else:
                        dmg = max(0, hit + actor_obj.get("dmg", 0))
                target["hp"] = max(0, target["hp"] - dmg)
                res = {
                    "type": "attack", "actor": "m", "actor_index": idx,
                    "target": "b", "target_index": target_idx, "roll": roll,
                    "damage": dmg, "absorbed": absorbed,
                }
                if ign_df:
                    res["ign_df"] = True
                if fatk_imm_used:
                    res["fatk_imm"] = True
                if atk_gb > 0:
                    res["gb_atk"] = atk_gb
                results.append(res)
        return results
    # применить умение стойкость
    elif action_kind == "stk":
        actor_obj = party[idx] if kind == "b" else monsters[idx]
        st = actor_obj.get("abilities", {}).get("stk")
        if st is None:
            raise ValueError("combat_action: stk, но у актора нет stk")
        if not st.can_use():
            raise ValueError("combat_action: stk исчерпан (r/b left)")
        st.use()
        return [{"type": "stk", "actor": kind, "actor_index": idx,
                 "stock": st.stock}]
    # применить умение Искра
    elif action_kind == "sprk":
        actor_obj = party[idx] if kind == "b" else monsters[idx]
        st = actor_obj.get("abilities", {}).get("sprk")
        if st is None:
            raise ValueError("combat_action: sprk, но у актора нет sprk")
        if not st.can_use():
            raise ValueError("combat_action: sprk исчерпан (r/b left)")
        if len(targets) != st.r_uses:
            raise ValueError(
                f"combat_action: sprk len(target)={len(targets)} != "
                f"r_uses={st.r_uses}")
        results = []
        for target_j in targets:
            if kind == "b":
                if target_j >= len(monsters):
                    raise ValueError(f"target {target_j} вне monsters")
                target = monsters[target_j]
                target_imm = "sprk_imm" in target.get("passive_ab", {})
            else:
                if target_j >= len(party):
                    raise ValueError(f"target {target_j} вне party")
                target = party[target_j]
                target_imm = "sprk_imm" in target.get("passive_ab", {})
            if target_imm:
                dmg = 0
                absorbed = True
                rolls = []
            else:
                absorbed = False
                rolls = [roll_d6() for _ in range(st.x)]
                dmg = sum(rolls) + actor_obj["at"]
            target["hp"] = max(0, target["hp"] - dmg)
            target_side = "m" if kind == "b" else "b"
            results.append({
                "type": "sprk", "actor": kind, "actor_index": idx,
                "target": target_side, "target_index": target_j,
                "rolls": rolls, "damage": dmg, "absorbed": absorbed,
            })
        st.use()
        return results   
    # применить умение Лечение
    elif action_kind == "heal":
        actor_obj = party[idx] if kind == "b" else monsters[idx]
        st = actor_obj.get("abilities", {}).get("heal")
        if st is None:
            raise ValueError("combat_action: heal, но у актора нет heal")
        if not st.can_use():
            raise ValueError("combat_action: heal исчерпан (r/b left)")
        if len(targets) != st.r_uses:
            raise ValueError(
                f"combat_action: heal len(target)={len(targets)} != "
                f"r_uses={st.r_uses}")
        results = []
        for target_j in targets:
            if kind == "b":
                if target_j >= len(party):
                    raise ValueError(f"target {target_j} вне party")
                target = party[target_j]
            else:
                if target_j >= len(monsters):
                    raise ValueError(f"target {target_j} вне monsters")
                target = monsters[target_j]
            target["hp"] = min(target["max_hp"], target["hp"] + st.x)
            results.append({
                "type": "heal", "actor": kind, "actor_index": idx,
                "target": kind, "target_index": target_j,
                "heal": st.x, "hp_after": target["hp"],
            })
        for _ in targets:
            st.use()
        return results
    # пропустить раунд
    elif action_kind == "skip":
        return []
    # неизвестный код
    else:
        raise ValueError(
            f"combat_action: kind={action_kind!r} не реализован (6.3+)")
# ============================================================
# Б О Й
# ============================================================
def run_combat(party: list, monsters: list, solver, msolver) -> tuple:
    """Проводит бой до победы или поражения команды.

       party -- боевые копии (make_fighter_copy), monsters -- боевые экземпляры.
       solver -- решатель за бойцов (Solver), msolver -- за монстров (MSolver).
       На каждую очередь вызывается combat_action(state) -> {"kind", "target"}.
       Возвращает (combat_log, changes): changes -- список дельт по порядку party:
       {"hp_delta", "xp_delta", "gold_delta"}. Оригиналы не трогаются.
    """
    hp_start = [b["hp"] for b in party]
    
    # активные способности: actor["abilities"] = {id: AbilityState}
    # пассивные способности: actor["passive_ab"]
    # AbilityState -- только для боевых умений с 4 параметрами
    # (stk/sprk/heal); остальные (std/chut/flee/...) -- 6.3+ / вне боя.
    for actor in party + monsters:
        abilities = {}
        passive_ab = {}
        for ab in actor.get("ability", []):
            ab_id = ab[0]
            if ab[0] in ("stk", "sprk", "heal"):
                _, x, r_uses, b_uses = ab
                abilities[ab_id] = AbilityState(ab_id, x, r_uses, b_uses)
            elif ab_id in ("ign_df", "sprk_imm", "fatk_imm", "gb_atk", "hp_x_n"):
                passive_ab[ab_id] = ab[1:]
        if abilities:
            actor["abilities"] = abilities
        if passive_ab:
            actor["passive_ab"] = passive_ab
    combat_log = {
        "party": [
            {**{k: b[k] for k in ("init", "dmg", "x_att", "gpc") if b.get(k)},
             "class": b["class"], "level": b["level"],
             "at": b["at"], "df": b["df"], "max_hp": b["max_hp"]}
            for b in party
        ],
        "monsters": [m["source"] for m in monsters],
        "rounds": [],
        "result": None,
        "xp_gained": 0,
        "gold_gained": 0,
    }
    round_num = 0

    # начало раунда
    while True:
        round_num += 1
        
        # сброс счётчиков "за раунд" у способностей
        for actor in party + monsters:
            for st in actor.get("abilities", {}).values():
                st.reset_round()
        hp_start_round = {
            "b": [b["hp"] for b in party],
            "m": [m["hp"] for m in monsters],
        }
        # снимок состояний способностей на начало раунда (для плеера)
        abilities_snap = {
            "b": [
                [{"id": st.id, "x": st.x, "r_left": st.r_left, "r_uses": st.r_uses,
                  "b_left": st.b_left, "b_uses": st.b_uses, "stock": st.stock}
                 for st in b.get("abilities", {}).values()]
                for b in party
            ],
            "m": [
                [{"id": st.id, "x": st.x, "r_left": st.r_left, "r_uses": st.r_uses,
                  "b_left": st.b_left, "b_uses": st.b_uses, "stock": st.stock}
                 for st in m.get("abilities", {}).values()]
                for m in monsters
            ],
        }
        monsters_alive = [m for m in monsters if m["hp"] > 0]
        party_alive = [b for b in party if b["hp"] > 0]
        if not party_alive:
            combat_log["result"] = "lose"
        elif not monsters_alive:
            combat_log["result"] = "win"
        elif round_num > config.MAX_COMBAT_STEPS:
            combat_log["result"] = "stuck"

        if combat_log["result"] is not None:
            combat_log["rounds"].append({
                "round": round_num,
                "hp_start_round": hp_start_round,
            })
            break

        # броски инициативы -- определение очерёдности хода
        participants = []
        init_b = [None] * len(party)
        init_m = [None] * len(monsters)
        for i, b in enumerate(party):
            if b["hp"] > 0:
                r = roll_d6() + b.get("init", 0)
                participants.append(("b", i, r))
                init_b[i] = r
        for i, m in enumerate(monsters):
            if m["hp"] > 0:
                r = roll_d6() + m.get("init", 0)
                participants.append(("m", i, r))
                init_m[i] = r
        random.shuffle(participants)
        participants.sort(key=lambda x: x[2], reverse=True)

        # раунд
        round_actions = []
        for kind, idx, init in participants:            
            if kind == "b":
                if party[idx]["hp"] <= 0:
                    continue
            else:
                if monsters[idx]["hp"] <= 0:
                    continue
            actor = (kind, idx)
            state = {
                "party": party,
                "monsters": monsters,
                "participants": participants,
                "round_num": round_num,
                "actor": actor,
            }
            action = (solver if kind == "b" else msolver).combat_action(state)
            round_actions.extend(
                _execute_action(action, actor, party, monsters)
            )
        combat_log["rounds"].append({
            "round": round_num,
            "hp_start_round": hp_start_round,
            "abilities": abilities_snap,
            "initiative": {"b": init_b, "m": init_m},
            "actions": round_actions,
        })

    if combat_log["result"] == "win":
        survivors = [b for b in party if b["hp"] > 0]
        total_xp = sum(m["xp"] for m in monsters)
        total_gd = sum(m["gd"] for m in monsters)
        # gpc -- +золото за бой, сумма по живым бойцам
        total_gd += sum(b.get("gpc", 0) for b in survivors)
        if survivors:
            xp_share = total_xp // len(survivors)
            xp_rest = total_xp % len(survivors)
            for i, b in enumerate(survivors):
                b["xp"] += xp_share
                if i == 0:
                    b["xp"] += xp_rest
            gd_share = total_gd // len(survivors)
            gd_rest = total_gd % len(survivors)
            for i, b in enumerate(survivors):
                b["gold"] += gd_share
                if i == 0:
                    b["gold"] += gd_rest
            combat_log["xp_gained"] = total_xp
            combat_log["gold_gained"] = total_gd

    changes = [
        {"hp_delta": party[i]["hp"] - hp_start[i],
         "xp_delta": party[i]["xp"],
         "gold_delta": party[i]["gold"]}
        for i in range(len(party))
    ]
    return combat_log, changes
