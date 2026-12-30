import os
import sys

from config import ConfigError, load_config
from manager import SearchManager
from rules import WEEKDAYS
from solver import find_impossible_day

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIGS = os.path.join(ROOT, "configs")
OUTPUT = os.path.join(ROOT, "rozpisy.txt")
DAY_NAMES = dict(zip(WEEKDAYS, ["Po", "Ut", "St", "Ct", "Pa", "So", "Ne"]))

HELP = """Prikazy:
  start      spusti hledani
  stav       ukaze prubeh a cinnost procesu
  pauza      pozastavi hledani
  resume     pokracuje po pauze
  restart    znovu nacte nastaveni a zacne od zacatku
  rozpis N   vypise N-ty nalezeny rozpis
  uloz       ulozi nalezene rozpisy do souboru rozpisy.txt
  pomoc      vypise tyto prikazy
  konec      okamzite ukonci cely program"""

STATES = {
    "ready": "ceka na prikaz start",
    "running": "hleda",
    "paused": "pozastaveno",
    "finished": "hotovo, prosly se vsechny moznosti",
    "limit": "hotovo, dosazen limit poctu rozpisu",
    "timeout": "ukonceno, vyprsel cas",
    "stopped": "ukonceno uzivatelem",
    "error": "chyba, nektery proces spadl a vysledek neni uplny",
}


def day_name(day):
    return f"{DAY_NAMES[WEEKDAYS[day % 7]]} (tyden {day // 7 + 1})"


def format_schedule(schedule):
    lines = [f"{'':14}{'DEN':34} NOC"]
    for day in range(len(schedule) // 2):
        day_team = ", ".join(schedule[day * 2]) or "-"
        night_team = ", ".join(schedule[day * 2 + 1]) or "-"
        lines.append(f"{day_name(day):14}{day_team:34} {night_team}")
    return "\n".join(lines)


class App:

    def __init__(self, path):
        self.path = path
        self.manager = None
        self.commands = {
            "start": self.start,
            "stav": self.show_status,
            "pauza": self.pause,
            "resume": self.resume,
            "restart": self.restart,
            "rozpis": self.show_schedule,
            "uloz": self.save,
            "pomoc": self.show_help,
        }

    # nacte a zkontroluje nastaveni, pri chybe vypise duvod a vrati None
    def load(self):
        try:
            config = load_config(self.path)
            impossible_day = find_impossible_day(config)
        except ConfigError as error:
            print(f"Chyba v nastaveni: {error}")
            return None
        except (TypeError, KeyError, AttributeError, ValueError, OSError) as error:
            print(f"Nastaveni ma spatny format: {error}")
            return None
        if impossible_day is not None:
            print(f"Zadny rozpis neexistuje: {day_name(impossible_day)} nejde podle pravidel obsadit.")
            return None
        return config

    def run(self):
        print("PLANOVANI SMEN")
        print(HELP)
        while True:
            try:
                words = input("> ").lower().split()
            except (EOFError, KeyboardInterrupt):   # Ctrl+C nebo zavreny vstup
                words = ["konec"]
            if not words:
                continue
            if words[0] == "konec":
                break
            if words[0] in self.commands:
                self.commands[words[0]](*words[1:2])
            else:
                print("Neznamy prikaz, napis pomoc")
        if self.manager:
            self.manager.stop()
        print("Program ukoncen.")

    def state(self):
        return self.manager.state if self.manager else "ready"

    def start(self, _=None):
        if self.state() in ("running", "paused"):
            print("Hledani uz bezi, pro nove hledani napis restart")
        else:
            self.restart()

    def restart(self, _=None):
        config = self.load()
        if config is None:   # puvodni hledani se pri chybe nerusi
            return
        if self.manager is None:
            self.manager = SearchManager(config, self.show_end)
        self.manager.restart(config)
        run = config["run"]
        modes = {"all": "bez omezeni", "limit": f"limit {run['limit']} rozpisu",
                 "timeout": f"nejvyse {run['timeout']} s"}
        print(f"Hledani spusteno: {run['processes']} procesu, {modes[run['mode']]}")

    def pause(self, _=None):
        if self.state() == "running":
            self.manager.pause()
        print(f"Stav: {STATES[self.state()]}")

    def resume(self, _=None):
        if self.state() == "paused":
            self.manager.resume()
        print(f"Stav: {STATES[self.state()]}")

    def show_status(self, _=None):
        print(f"Stav: {STATES[self.state()]}")
        if self.manager is None:
            return
        manager = self.manager
        print(f"Nalezeno rozpisu: {manager.found()}, cas: {manager.elapsed():.1f} s")
        print(f"Hotova prace: {sum(manager.parts_done)} z {manager.part_count} casti")
        for index, worker in enumerate(manager.workers):
            print(f"  proces {index + 1} (PID {worker.pid}): {manager.activity(index)}, "
                  f"casti: {manager.parts_done[index]}, nalezl: {manager.counts[index]}")

    # zavola se z vlakna collector, jakmile hledani skonci
    def show_end(self):
        manager = self.manager
        if manager.state == "stopped":
            return
        print(f"\nHledani skoncilo: {STATES[manager.state]}")
        print(f"Nalezeno rozpisu: {manager.found()}, cas: {manager.elapsed():.1f} s")
        if manager.schedules:
            print("Napis rozpis 1 pro zobrazeni nebo uloz pro ulozeni do souboru")
        elif manager.state == "finished":
            print("Zadny rozpis neexistuje, pravidla si navzajem odporuji nebo je malo lekaru")
        print("> ", end="", flush=True)

    def show_schedule(self, number="1"):
        count = len(self.manager.schedules) if self.manager else 0
        if number.isdecimal() and 1 <= int(number) <= count:
            print(format_schedule(self.manager.schedules[int(number) - 1]))
        else:
            print(f"Takovy rozpis neni, k zobrazeni je jich {count}")

    def save(self, _=None):
        schedules = list(self.manager.schedules) if self.manager else []
        if not schedules:
            print("Zatim neni co ulozit")
            return
        try:
            with open(OUTPUT, "w", encoding="utf-8") as file:
                for number, schedule in enumerate(schedules, 1):
                    file.write(f"Rozpis {number}\n{format_schedule(schedule)}\n\n")
            print(f"Ulozeno {len(schedules)} rozpisu do {OUTPUT}")
        except OSError as error:
            print(f"Soubor nejde ulozit: {error}")

    def show_help(self, _=None):
        print(HELP)


def choose_config():
    names = sorted(name for name in os.listdir(CONFIGS) if name.endswith(".json"))
    print("Nastaveni ve slozce configs:")
    for number, name in enumerate(names, 1):
        print(f"  {number}. {name}")
    while True:
        answer = input("Cislo nastaveni: ").strip()
        if answer.isdecimal() and 1 <= int(answer) <= len(names):
            return os.path.join(CONFIGS, names[int(answer) - 1])
        print("Takove cislo v seznamu neni")


if __name__ == "__main__":
    try:
        chosen = sys.argv[1] if len(sys.argv) > 1 else choose_config()
        App(chosen).run()
    except (EOFError, KeyboardInterrupt):
        print("\nProgram ukoncen.")