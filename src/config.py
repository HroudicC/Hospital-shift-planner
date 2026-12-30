import json

MODES = ("all", "limit", "timeout")


class ConfigError(Exception):
    pass

def check_number(section, key, minimum):
    value = section.get(key)
    if type(value) is not int or value < minimum:
        raise ConfigError(f"'{key}' musi byt cele cislo, nejmene {minimum}")


def validate(config):
    for key in ("days", "demand", "doctors", "rules", "run"):
        if key not in config:
            raise ConfigError(f"Chybi povinna cast '{key}'")

    check_number(config, "days", 1)

    for day_type in ("weekday", "weekend"):
        if day_type not in config["demand"]:
            raise ConfigError(f"V 'demand' chybi '{day_type}'")
        for shift in ("day", "night"):
            check_number(config["demand"][day_type], shift, 0)

    names = [doctor.get("name") for doctor in config["doctors"]]
    if not names or not all(names):
        raise ConfigError("Je potreba aspon jeden lekar a kazdy musi mit jmeno")
    if len(names) != len(set(names)):
        raise ConfigError("Dva lekari maji stejne jmeno")

    for rule in config["rules"]:
        if "type" not in rule:
            raise ConfigError(f"Pravidlo nema 'type': {rule}")
        if "doctor" in rule and rule["doctor"] not in names:
            raise ConfigError(f"Pravidlo pouziva neznameho lekare: {rule['doctor']}")

    check_number(config["run"], "processes", 1)
    check_number(config["run"], "limit", 1)
    check_number(config["run"], "timeout", 1)
    if config["run"].get("mode") not in MODES:
        raise ConfigError(f"'mode' musi byt jedno z: {', '.join(MODES)}")


def load_config(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as file:
            config = json.load(file)
    except FileNotFoundError:
        raise ConfigError(f"Soubor {path} neexistuje")
    except json.JSONDecodeError as error:
        raise ConfigError(f"Chyba v JSON na radku {error.lineno}: {error.msg}")
    validate(config)
    return config