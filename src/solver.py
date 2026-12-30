from itertools import combinations

from rules import SHIFTS, create_rules


class Solver:

    def __init__(self, config, checkpoint=None):
        self.checkpoint = checkpoint   # funkce, kterou hledani obcas zavola (pauza, konec)
        self.steps = 0
        rules = create_rules(config)
        simple_rules = [rule for rule in rules if not rule.uses_history]
        self.history_rules = [rule for rule in rules if rule.uses_history]
        self.shift_count = config["days"] * 2
        names = [doctor["name"] for doctor in config["doctors"]]

        # pro kazdou smenu si predem pripravi tymy, ktere na ni vubec smi
        self.teams = []
        for number in range(self.shift_count):
            day_type = "weekend" if number // 2 % 7 >= 5 else "weekday"
            size = config["demand"][day_type][SHIFTS[number % 2]]
            self.teams.append([team for team in combinations(names, size)
                               if all(rule.allows([], number, team) for rule in simple_rules)])

    def search(self, schedule, length):
        self.steps += 1
        if self.checkpoint and self.steps % 100 == 0:
            self.checkpoint()
        number = len(schedule)
        if number == length:
            yield schedule
            return
        for team in self.teams[number]:
            if all(rule.allows(schedule, number, team) for rule in self.history_rules):
                yield from self.search(schedule + [team], length)

# najde den, ktery nejde obsadit ani sam o sobe (0 = prvni pondeli), jinak vrati None
def find_impossible_day(config):
    # minimum smen se neda posoudit z jednoho dne, proto se tu vynecha
    rules = [rule for rule in config["rules"] if rule["type"] != "min_shifts"]
    solver = Solver({**config, "rules": rules})
    for day in range(config["days"]):
        empty_schedule = [()] * (day * 2)   # predchozi dny bez lekaru
        if next(solver.search(empty_schedule, day * 2 + 2), None) is None:
            return day
    return None