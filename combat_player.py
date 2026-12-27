"""Плеер одного боя Forge & Die II.

Читает JSON-лог партии и номер шага с боем, показывает:
- заголовок: шаг, игра, прогон, результат боя;
- левая панель — бойцы команды (class, level, at, df, hp/max_hp, инициатива);
- правая панель — монстры (at, df, hp/max_hp, инициатива);
- средняя верх — список раундов;
- средняя низ — текст действий выделенного раунда.

Запуск: python combat_player.py <log_path> <step_index>
"""

import json
import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import data

# ============================================================================================================
# Человекочитаемые имена
# ============================================================================================================
def opponent_name(source: dict) -> str:
    """Готовая строка противника по source: монстр или обитатель лагеря."""
    t = source.get("type")
    if t == "monster":
        pool = source["pool"]
        monster = source["monster"]
        try:
            src = data.MONSTERS[pool][monster]
            name = src["name"]
            race = src.get("race")
            if race is not None:
                name = f"{data.RACE_NAMES[race]}-{name}"
        except (IndexError, KeyError):
            name = "?"
        return f"{name} ({pool + 1}.{monster + 1})"
    if t == "special":
        index = source["index"]
        try:
            name = data.SPECIAL_MONSTERS[index]["name"]
        except (IndexError, KeyError):
            name = "?"
        return name
    if t == "camp":
        cls = data.CLASS_NAMES.get(source["class"], source["class"])
        return f"{cls} ур.{source['level']}"
    if t == "mimic":
        floor = source.get("floor", 0)
        try:
            name = data.MIMICS[floor]["name"]
        except (IndexError, KeyError):
            name = "?"
        return name
    return "?"
# ------------------------------------------------------------
def opponent_stats(source: dict) -> dict:
    """Базовые статы противника из data: at, df, hp (новый формат bonus)."""
    t = source.get("type")
    if t == "monster":
        b = data.MONSTERS[source["pool"]][source["monster"]]["bonus"]
    elif t == "special":
        b = data.SPECIAL_MONSTERS[source["index"]]["bonus"]
    elif t == "camp":
        b = data.CLASSES[source["class"]][source["level"] - 1]["bonus"]
    elif t == "mimic":
        b = data.MIMICS[source["floor"]]["bonus"]
    else:
        return {"at": "?", "df": "?", "hp": "?"}
    result = {"at": b.get("at", 0), "df": b.get("df", 0), "hp": b.get("hp", 0)}
    for key in ("init", "dmg", "x_att", "gpc"):
        if b.get(key):
            result[key] = b[key]
    return result
# ------------------------------------------------------------
def result_name(result: str) -> str:
    return {"win": "победа", "lose": "поражение",
            "stuck": "зависание"}.get(result, result)
# ------------------------------------------------------------
def combat_title(monsters: list) -> str:
    """Заголовок боя по типу противников (все одного типа)."""
    types = {m.get("type") for m in monsters}
    if types == {"monster"}:
        return "Бой с монстрами"
    if types == {"camp"}:
        return "Бой с обитателем лагеря"
    return "Бой"
# ============================================================================================================
# Приложение
# ============================================================================================================
class CombatPlayerApp:
    def __init__(self, root: tk.Tk, log: dict, step_index: int):
        self.root = root
        self.log = log
        self.step_index = step_index
        self.step = log["steps"][step_index]
        self.combat = self.step["combat"]
        self.rounds = self.combat.get("rounds", [])
        self.party = self.combat.get("party", [])
        self.monsters = self.combat.get("monsters", [])

        game_id = log.get("game_id", "?")
        run_id = log.get("run_id", "?")

        self.root.title(
            f"Forge & Die II — Combat Player — игра {game_id:04d}, шаг {step_index}"
        )
        self.root.geometry("600x600")

        self.create_widgets(game_id, run_id)
        self.fill_rounds()
        if self.rounds:
            self.select_round(len(self.rounds) - 1)

    # --------------------------------------------------------
    def create_widgets(self, game_id, run_id):
        # Заголовок
        header = tk.Frame(self.root)
        header.pack(side=tk.TOP, fill=tk.X, padx=5, pady=5)

        line1 = f"Бой на шаге {self.step_index}, игры {game_id:04d}, прогона {run_id}"
        tk.Label(header, text=line1, font=("TkDefaultFont", 12, "bold"),
                 anchor="w").pack(side=tk.TOP, fill=tk.X)

        res = result_name(self.combat.get("result", "?"))
        xp = self.combat.get("xp_gained", 0)
        gd = self.combat.get("gold_gained", 0)
        title = combat_title(self.monsters)
        line2 = f"{title}. Результат: {res}, XP +{xp}, золото +{gd}"
        tk.Label(header, text=line2, font=("TkDefaultFont", 9),
                 anchor="w").pack(side=tk.TOP, fill=tk.X)
        
        # Действия — прижаты к низу, на всю ширину, фиксированная высота
        actions_frame = tk.Frame(self.root)
        actions_frame.pack(side=tk.BOTTOM, fill=tk.X, expand=False, padx=5, pady=(0, 5))
        tk.Label(actions_frame, text="Действия", anchor="w").pack(side=tk.TOP, fill=tk.X)
        self.actions_text = tk.Text(actions_frame, height=9, wrap=tk.WORD, font=("Courier", 12))
        self.actions_text.pack(side=tk.TOP, fill=tk.X)

        # Верхний ряд: Три панели
        body = tk.Frame(self.root)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Левая: бойцы
        left = tk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tk.Label(left, text="Бойцы", anchor="w").pack(side=tk.TOP, fill=tk.X)
        self.party_text = tk.Text(left, width=1, wrap=tk.WORD, font=("Courier", 12))
        self.party_text.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Средняя: раунды
        middle = tk.Frame(body)
        middle.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8)
        tk.Label(middle, text="Раунды", anchor="w").pack(side=tk.TOP, fill=tk.X)
        self.rounds_tree = ttk.Treeview(middle, columns=("round",), show="headings", height=14)
        self.rounds_tree.heading("round", text="Раунд")
        self.rounds_tree.column("round", width=1, anchor="center")
        self.rounds_tree.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.rounds_tree.bind("<<TreeviewSelect>>", self.on_round_select)

        # Правая: монстры
        right = tk.Frame(body)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tk.Label(right, text="Монстры", anchor="w").pack(side=tk.TOP, fill=tk.X)
        self.monsters_text = tk.Text(right, width=1, wrap=tk.WORD, font=("Courier", 12))
        self.monsters_text.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    # --------------------------------------------------------
    def fill_rounds(self):
        for item in self.rounds_tree.get_children():
            self.rounds_tree.delete(item)
        for idx, r in enumerate(self.rounds):
            self.rounds_tree.insert("", "end", iid=str(idx),
                                    values=(f"Раунд {r.get('round', idx + 1)}",))

    def select_round(self, idx: int):
        self.rounds_tree.selection_set(str(idx))
        self.rounds_tree.see(str(idx))

    def on_round_select(self, event):
        sel = self.rounds_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        self.update_panels(idx)
        self.update_actions(idx)

    # --------------------------------------------------------
    def update_panels(self, round_idx: int):
        """Левая/правая панели: HP и инициатива на начало выделенного раунда."""
        r = self.rounds[round_idx]
        hp_start = r.get("hp_start_round", {"b": [], "m": []})
        hp_b = hp_start.get("b", [])
        hp_m = hp_start.get("m", [])
        fled_m = r.get("fled_start_round", {}).get("m", [])
        fled_b = r.get("fled_start_round", {}).get("b", [])
        initiative = r.get("initiative")
        init_b = initiative.get("b", []) if initiative else []
        init_m = initiative.get("m", []) if initiative else []

        # Бойцы
        blocks = []
        for i, b in enumerate(self.party):
            hp = hp_b[i] if i < len(hp_b) else "?"
            cls = data.CLASS_NAMES.get(b["class"], b["class"])
            in_part =   f"  ин.{b['init']:+d},\n" if b.get("init") else ""
            dmg_part =  f"  дмг.{b['dmg']:+d},\n" if b.get("dmg") else ""
            xatt_part = f"  ×{b['x_att']} ат.,\n" if b.get("x_att") else ""
            gpc_part =  f"  зол.+{b['gpc']},\n" if b.get("gpc") else ""
            # сбежал ли?
            fled = fled_b[i] if i < len(fled_b) else False
            f_status = " [сбежал]" if fled else ""
            # навыки бойца
            abils = (r.get("abilities", {}).get("b") or [])
            abil_part = ""
            if i < len(abils) and abils[i]:
                for st in abils[i]:
                    if st["id"] == "stk":
                        abil_part += (
                            f"  Стойк {st['x']}×{st['r_uses']}: "
                            f"{st['b_left']}/{st['b_uses']}, "
                            f"акт: {st['stock']},\n"
                        )
                    elif st["id"] == "sprk":
                        abil_part += (
                            f"  Искра {st['x']}×{st['r_uses']}: "
                            f"{st['b_left']}/{st['b_uses']},\n"
                        )
                    elif st["id"] == "heal":
                        abil_part += (
                            f"  Молит {st['x']}×{st['r_uses']}: "
                            f"{st['b_left']}/{st['b_uses']},\n"
                        )            
            # результат броска инициативы
            init = init_b[i] if i < len(init_b) else None
            init_part = f"Бросок иниц.: {init}" if init is not None else ""
            blocks.append(
                f"{cls} ур.{b['level']}:{f_status}\n"
                f"  ат.{b['at']}, зщ.{b['df']},\n"
                f"  зд.{hp}/{b['max_hp']},\n"
                f"{dmg_part}{xatt_part}{in_part}{gpc_part}{abil_part}"
                f"{init_part}"
            )
        self.party_text.delete("1.0", tk.END)
        self.party_text.insert(tk.END, "\n\n".join(blocks) if blocks else "—")

        # Противники (монстры или обитатели лагерей)        
        blocks = []
        for i, src_entry in enumerate(self.monsters):
            src = opponent_stats(src_entry)
            hp = hp_m[i] if i < len(hp_m) else "?"            
            in_part =   f"  ин.{src['init']:+d},\n" if src.get("init") else ""
            dmg_part =  f"  дмг.{src['dmg']:+d},\n" if src.get("dmg") else ""
            xatt_part = f"  ×{src['x_att']} ат.,\n" if src.get("x_att") else ""
            gpc_part =  f"  зол.+{src['gpc']},\n" if src.get("gpc") else ""
            # сбежал ли?
            fled = fled_m[i] if i < len(fled_m) else False
            f_status = " [сбежал]" if fled else ""
            # навыки монстра
            abils = (r.get("abilities", {}).get("m") or [])
            abil_part = ""
            if i < len(abils) and abils[i]:
                for st in abils[i]:
                    if st["id"] == "stk":
                        abil_part += (
                            f"  Стойк {st['x']}×{st['r_uses']}: "
                            f"{st['b_left']}/{st['b_uses']}, "
                            f"акт: {st['stock']},\n"
                        )
                    elif st["id"] == "sprk":
                        abil_part += (
                            f"  Искра {st['x']}×{st['r_uses']}: "
                            f"{st['b_left']}/{st['b_uses']},\n"
                        )
                    elif st["id"] == "heal":
                        abil_part += (
                            f"  Молит {st['x']}×{st['r_uses']}: "
                            f"{st['b_left']}/{st['b_uses']},\n"
                        )
            # результат броска инициативы
            init = init_m[i] if i < len(init_m) else None
            init_part = f"Бросок иниц.: {init}" if init is not None else ""
            blocks.append(
                f"{opponent_name(src_entry)}{f_status}\n"
                f"  ат.{src['at']}, зщ.{src['df']},\n"
                f"  зд.{hp}/{src['hp']},\n"
                f"{dmg_part}{xatt_part}{in_part}{gpc_part}{abil_part}"
                f"{init_part}"
            )            
        self.monsters_text.delete("1.0", tk.END)
        self.monsters_text.insert(tk.END, "\n\n".join(blocks) if blocks else "—")

    # --------------------------------------------------------
    def update_actions(self, round_idx: int):
        """Текстовая панель: действия выделенного раунда."""
        r = self.rounds[round_idx]
        actions = r.get("actions", [])
        is_final = "initiative" not in r

        if is_final:
            res = result_name(self.combat.get("result", "?"))
            xp = self.combat.get("xp_gained", 0)
            gd = self.combat.get("gold_gained", 0)
            text = (f"Бой завершён: {res}.\n"
                    f"XP +{xp}, золото +{gd}")
        else:
            if not actions:
                text = "(в этом раунде не было действий)"
            else:
                lines = ["Действия:"]
                for n, a in enumerate(actions, start=1):
                    actor = self.action_actor_name(a)
                    a_type = a.get("type")
                    if a_type == "attack":
                        target = self.action_target_name(a)
                        if a.get("fatk_imm"):
                            dmg_txt = "иммунитет к первой атаке"
                        elif a.get("absorbed"):
                            dmg_txt = "урон поглощён (стойкость)"
                        else:
                            dmg_txt = f"урон {a.get('damage', '?')}"
                        suffix1 = ", игнор защиты" if a.get("ign_df") else ""
                        suffix2 = f", +{a['gb_atk']} к атаке от короля" if a.get("gb_atk") else ""
                        lines.append(
                            f"{n}. {actor} атакует {target}: "
                            f"d6={a.get('roll', '?')}, {dmg_txt}{suffix1}{suffix2}"
                        )
                    elif a_type == "stk":
                        lines.append(
                            f"{n}. {actor}: Стойкость "
                            f"(поглощение: {a.get('stock', '?')})"
                        )
                    elif a_type == "sprk":
                        target = self.action_target_name(a)
                        rolls = a.get("rolls", [])
                        suffix = "иммунитет к искрам" if a.get("absorbed") else f"урон {a.get('damage', '?')}"                        
                        lines.append(
                            f"{n}. {actor} осыпает искрами {target}: "
                            f"d6={a.get('rolls', [])}, {suffix}"
                        )
                    elif a_type == "heal":
                        target = self.action_target_name(a)
                        lines.append(
                            f"{n}. {actor} лечит {target}: "
                            f"+{a.get('heal', '?')} (HP {a.get('hp_after', '?')})"
                        )
                    elif a_type == "smm":
                        ref = a.get("ref")
                        if a.get("summoned"):
                            lines.append(
                                f"{n}. {actor}: призыв {ref} "
                                f"(новый индекс {a.get('new_index')})"
                            )
                        else:
                            lines.append(
                                f"{n}. {actor}: призыв {ref} не удался "
                                f"(уже в бою)"
                            )
                    elif a_type == "flee":
                        lines.append(f"{n}. {actor}: сбегает из боя")
                    elif a_type == "breath":
                        target = self.action_target_name(a)
                        suffix = "урон поглощён" if a.get("absorbed") else f"урон {a.get('damage', '?')}"
                        lines.append(
                            f"{n}. {actor} — пламенное дыхание по {target}: "
                            f"d6={a.get('roll', '?')}, {suffix}"
                        )
                    else:
                        lines.append(
                            f"{n}. {actor}: неизвестное действие "
                            f"({a_type!r})"
                        )
                text = "\n".join(lines)

        self.actions_text.delete("1.0", tk.END)
        self.actions_text.insert(tk.END, text)

    # --------------------------------------------------------
    def action_actor_name(self, a: dict) -> str:
        kind = a.get("actor")
        idx = a.get("actor_index", 0)
        if kind == "b":
            if idx < len(self.party):
                b = self.party[idx]
                return data.CLASS_NAMES.get(b["class"], b["class"])
            return f"боец {idx}"
        if idx < len(self.monsters):
            return opponent_name(self.monsters[idx])
        return f"противник {idx}"

    def action_target_name(self, a: dict) -> str:
        idx = a.get("target_index", 0)
        side = a.get("target", "m")
        if side == "b":
            if idx < len(self.party):
                b = self.party[idx]
                return data.CLASS_NAMES.get(b["class"], b["class"])
            return f"боец {idx}"
        else:
            if idx < len(self.monsters):
                return opponent_name(self.monsters[idx])
            return f"противник {idx}"

# ============================================================================================================
# main
# ============================================================================================================
def main():
    if len(sys.argv) < 3:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "combat_player",
            "Запускайте из game_player (кнопка «Открыть бой»).\n"
            "Использование: combat_player.py <log_path> <step_index>"
        )
        root.destroy()
        return

    log_path = sys.argv[1]
    try:
        step_index = int(sys.argv[2])
    except ValueError:
        return

    if not os.path.isfile(log_path):
        return

    with open(log_path, "r", encoding="utf-8") as f:
        log = json.load(f)

    steps = log.get("steps", [])
    if step_index < 0 or step_index >= len(steps):
        return
    if not steps[step_index].get("combat"):
        return

    root = tk.Tk()
    app = CombatPlayerApp(root, log, step_index)
    root.mainloop()


if __name__ == "__main__":
    main()
