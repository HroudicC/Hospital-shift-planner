import multiprocessing
import os
import queue
import signal
import threading
import time

from solver import Solver

SAVED_SCHEDULES = 1000   # vic rozpisu od jednoho procesu se uz neuklada, jen pocita


class SearchStopped(Exception):
    pass


# kdyz nekdo nasilim zavre hlavni program, vypocetni proces skonci taky
def watch_parent():
    multiprocessing.parent_process().join()
    os._exit(1)


# tohle bezi v kazdem vypocetnim procesu
def work(index, config, tasks, results, counts, parts_done, resume_event, stop_event):
    signal.signal(signal.SIGINT, signal.SIG_IGN)   # Ctrl+C resi jen hlavni proces
    threading.Thread(target=watch_parent, daemon=True).start()

    def checkpoint():
        resume_event.wait()   # pri pauze tady proces spi
        if stop_event.is_set():
            raise SearchStopped

    run = config["run"]
    saved = run["limit"] if run["mode"] == "limit" else SAVED_SCHEDULES
    solver = Solver(config, checkpoint)
    try:
        while True:
            checkpoint()
            part = tasks.get()
            if part is None:   # zadna dalsi prace neni
                break
            for start in part:
                for schedule in solver.search(start, solver.shift_count):
                    counts[index] += 1
                    if counts[index] <= saved:
                        results.put(schedule)
                    if run["mode"] == "limit" and counts[index] == saved:
                        return   # cely limit nasel sam, vic uz neni potreba
            parts_done[index] += 1
    except SearchStopped:
        pass


class SearchManager:

    def __init__(self, config, on_end=None):
        self.config = config
        self.on_end = on_end   # funkce, ktera se zavola po skonceni hledani
        self.state = "ready"
        self.schedules = []
        self.workers = []
        self.lock = threading.Lock()   # stav meni hlavni vlakno i collector

    # najde zacatky rozpisu a rozdeli je do balicku, 20 na kazdy proces
    def split_work(self):
        solver = Solver(self.config)
        part_count = self.process_count * 20
        starts = [[]]
        length = 0
        while len(starts) < part_count and length < solver.shift_count:
            length += 1
            starts = [longer for start in starts for longer in solver.search(start, length)]
        return [starts[i::part_count] for i in range(part_count)]

    def start(self):
        self.process_count = self.config["run"]["processes"]
        self.schedules = []
        self.time_before_pause = 0
        self.started_at = time.monotonic()

        self.tasks = multiprocessing.Queue()
        self.tasks.cancel_join_thread()   # nerozdana prace nesmi zdrzet konec programu
        self.results = multiprocessing.Queue()
        self.resume_event = multiprocessing.Event()
        self.resume_event.set()
        self.stop_event = multiprocessing.Event()
        # kazdy proces zapisuje jen do sve bunky, proto neni potreba zamek
        self.counts = multiprocessing.Array("q", self.process_count, lock=False)
        self.parts_done = multiprocessing.Array("i", self.process_count, lock=False)

        parts = self.split_work()
        self.part_count = len(parts)
        for part in parts:
            self.tasks.put(part)
        for _ in range(self.process_count):
            self.tasks.put(None)   # pro kazdy proces jedna znacka konce

        self.workers = []
        for index in range(self.process_count):
            worker = multiprocessing.Process(
                target=work, daemon=True,
                args=(index, self.config, self.tasks, self.results, self.counts,
                      self.parts_done, self.resume_event, self.stop_event))
            worker.start()
            self.workers.append(worker)

        self.state = "running"
        self.collector = threading.Thread(target=self.collect, daemon=True)
        self.collector.start()

    def pause(self):
        with self.lock:
            if self.state == "running":
                self.time_before_pause = self.elapsed()
                self.state = "paused"
                self.resume_event.clear()

    def resume(self):
        with self.lock:
            if self.state == "paused":
                self.started_at = time.monotonic()
                self.state = "running"
                self.resume_event.set()

    def stop(self):
        if self.state == "ready":
            return
        self.finish("stopped")
        for worker in self.workers:
            worker.join(timeout=2)
            if worker.is_alive():   # neskoncil sam, ukonci se nasilim
                worker.terminate()
        self.wait()

    def restart(self, config):
        self.stop()
        self.config = config
        self.start()

    # ukonci hledani a zapamatuje si duvod, plati jen prvni duvod
    def finish(self, state):
        with self.lock:
            if self.state not in ("running", "paused"):
                return
            self.time_before_pause = self.elapsed()
            self.state = state
            if state == "error":
                for worker in self.workers:
                    worker.terminate()
            else:
                self.stop_event.set()
                self.resume_event.set()   # vzbudi procesy, ktere spi v pauze

    # bezi ve vlakne hlavniho procesu a vybira nalezene rozpisy z fronty
    def collect(self):
        while True:
            working = any(worker.is_alive() for worker in self.workers)
            self.check_end()
            try:
                schedule = self.results.get(timeout=0.1)
                if self.state != "limit":   # po dosazeni limitu uz se nic nepridava
                    self.schedules.append(schedule)
            except queue.Empty:
                if not working:   # procesy skoncily a fronta je prazdna
                    break
        self.finish("finished")
        if self.on_end:
            self.on_end()

    def check_end(self):
        run = self.config["run"]
        if any(worker.exitcode not in (None, 0) for worker in self.workers):
            self.finish("error")   # nektery proces spadl, vysledek by nebyl uplny
        elif run["mode"] == "limit" and len(self.schedules) >= run["limit"]:
            self.finish("limit")
        elif run["mode"] == "timeout" and self.elapsed() >= run["timeout"]:
            self.finish("timeout")

    # co prave dela jeden proces
    def activity(self, index):
        worker = self.workers[index]
        if worker.is_alive():
            return "spi" if self.state == "paused" else "hleda"
        return "skoncil" if worker.exitcode == 0 else "spadl nebo byl ukoncen"

    def wait(self):
        self.collector.join()

    # cas hledani v sekundach, pauza se nepocita
    def elapsed(self):
        if self.state == "running":
            return self.time_before_pause + time.monotonic() - self.started_at
        return self.time_before_pause

    def found(self):
        if self.config["run"]["mode"] == "limit":
            return len(self.schedules)
        return sum(self.counts)