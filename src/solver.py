from itertools import combinations

from rules import SHIFTS, create_rules


class Solver:

    def __init__(self, config):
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
        number = len(schedule)
        if number == length:
            yield schedule
            return
        for team in self.teams[number]:
            if all(rule.allows(schedule, number, team) for rule in self.history_rules):
                yield from self.search(schedule + [team], length)