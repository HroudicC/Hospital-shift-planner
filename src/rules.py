from config import ConfigError, check_number

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
SHIFTS = ["day", "night"]
OPTIONAL_FIELDS = {"type", "doctor", "weekdays", "weeks", "shifts", "per"}


class Rule:

    fields = ()            # povinne polozky pravidla v JSON
    uses_history = False   # True = pravidlo se diva i na predchozi smeny

    def __init__(self, data, config):
        for field in self.fields:
            if field not in data:
                raise ConfigError(f"Pravidlu '{data['type']}' chybi '{field}'")
        unknown = set(data) - OPTIONAL_FIELDS - set(self.fields)
        if unknown:
            raise ConfigError(f"Pravidlo '{data['type']}' nezna: {', '.join(unknown)}")
        if "count" in data:
            check_number(data, "count", 0)

        names = [doctor["name"] for doctor in config["doctors"]]
        weeks = list(range(1, (config["days"] - 1) // 7 + 2))
        self.data = data
        self.shift_count = config["days"] * 2
        self.doctors = [data["doctor"]] if "doctor" in data else names

        # pro kazdou smenu si predem spocita, jestli na ni pravidlo plati
        weekdays = self.read_list("weekdays", WEEKDAYS)
        shifts = self.read_list("shifts", SHIFTS)
        weeks = self.read_list("weeks", weeks)
        self.active = []
        for number in range(self.shift_count):
            day = number // 2
            self.active.append(WEEKDAYS[day % 7] in weekdays
                               and SHIFTS[number % 2] in shifts
                               and day // 7 + 1 in weeks)

    def read_list(self, field, allowed):
        values = self.data.get(field, allowed)
        if type(values) is not list or not set(values) <= set(allowed):
            raise ConfigError(f"'{field}' v pravidle '{self.data['type']}' musi byt seznam z: {allowed}")
        return values

    def allows(self, schedule, number, team):
        raise NotImplementedError


class Unavailable(Rule):

    def allows(self, schedule, number, team):
        return not (self.active[number] and any(doctor in team for doctor in self.doctors))


class Qualification(Rule):
    fields = ("qualification", "count")

    def __init__(self, data, config):
        super().__init__(data, config)
        self.qualified = [doctor["name"] for doctor in config["doctors"]
                          if data["qualification"] in doctor.get("qualifications", [])]

    def allows(self, schedule, number, team):
        if not self.active[number] or not team:
            return True
        return len([doctor for doctor in team if doctor in self.qualified]) >= self.data["count"]


class NotTogether(Rule):
    fields = ("group",)

    def __init__(self, data, config):
        super().__init__(data, config)
        self.group = self.read_list("group", [doctor["name"] for doctor in config["doctors"]])

    def allows(self, schedule, number, team):
        return not self.active[number] or len([doctor for doctor in team if doctor in self.group]) <= 1


class OnlyWith(Rule):
    fields = ("doctor", "group")

    def __init__(self, data, config):
        super().__init__(data, config)
        self.group = self.read_list("group", [doctor["name"] for doctor in config["doctors"]])

    def allows(self, schedule, number, team):
        if not self.active[number] or self.data["doctor"] not in team:
            return True
        return any(doctor in team for doctor in self.group)


class NoDayAfterNight(Rule):
    uses_history = True

    def allows(self, schedule, number, team):
        if number % 2 == 1 or number == 0 or not self.active[number]:
            return True
        return not any(doctor in team and doctor in schedule[number - 1] for doctor in self.doctors)


class MaxInRow(Rule):
    fields = ("count",)
    uses_history = True

    def works(self, doctor, schedule, day):
        return any(self.active[number] and doctor in schedule[number] for number in (day * 2, day * 2 + 1))

    def allows(self, schedule, number, team):
        if not self.active[number]:
            return True
        for doctor in self.doctors:
            if doctor in team:
                in_row = 1
                day = number // 2 - 1
                while day >= 0 and self.works(doctor, schedule, day):
                    in_row += 1
                    day -= 1
                if in_row > self.data["count"]:
                    return False
        return True


class ShiftLimit(Rule):
    fields = ("count",)
    uses_history = True

    def __init__(self, data, config):
        super().__init__(data, config)
        lengths = {"day": 2, "week": 14, "all": self.shift_count}
        if data.get("per", "all") not in lengths:
            raise ConfigError("'per' musi byt jedno z: day, week, all")
        self.length = lengths[data.get("per", "all")]

    def count_shifts(self, doctor, schedule, number, team):
        start = number - number % self.length
        total = 1 if self.active[number] and doctor in team else 0
        for i in range(start, number):
            if self.active[i] and doctor in schedule[i]:
                total += 1
        return total


class MaxShifts(ShiftLimit):

    def allows(self, schedule, number, team):
        return all(self.count_shifts(doctor, schedule, number, team) <= self.data["count"]
                   for doctor in self.doctors if doctor in team)


class MinShifts(ShiftLimit):

    def allows(self, schedule, number, team):
        start = number - number % self.length
        if not any(self.active[start:start + self.length]):
            return True
        remaining = sum(self.active[number + 1:start + self.length])
        return all(self.count_shifts(doctor, schedule, number, team) + remaining >= self.data["count"]
                   for doctor in self.doctors)


RULE_TYPES = {
    "unavailable": Unavailable,
    "qualification": Qualification,
    "not_together": NotTogether,
    "only_with": OnlyWith,
    "no_day_after_night": NoDayAfterNight,
    "max_in_row": MaxInRow,
    "max_shifts": MaxShifts,
    "min_shifts": MinShifts,
}


def create_rules(config):
    rules = []
    for data in config["rules"]:
        if data["type"] not in RULE_TYPES:
            raise ConfigError(f"Neznamy typ pravidla '{data['type']}', povolene: {', '.join(RULE_TYPES)}")
        rule_class = RULE_TYPES[data["type"]]
        rules.append(rule_class(data, config))
    return rules