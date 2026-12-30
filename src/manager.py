import multiprocessing
import queue
import threading

from solver import Solver

SAVED_SCHEDULES = 1000   # vic rozpisu od jednoho procesu se uz neuklada, jen pocita


def work(index, config, tasks, results, counts):
    solver = Solver(config)
    while True:
        start = tasks.get()
        if start is None:   # zadna dalsi prace neni
            break
        for schedule in solver.search(start, solver.shift_count):
            counts[index] += 1
            if counts[index] <= SAVED_SCHEDULES:
                results.put(schedule)


class SearchManager:

    def __init__(self, config):
        self.config = config
        self.process_count = config["run"]["processes"]
        self.schedules = []

    # rozdeli praci na zacatky rozpisu, aby jich bylo aspon 20 na proces
    def split_work(self):
        solver = Solver(self.config)
        starts = [[]]
        length = 0
        while len(starts) < self.process_count * 20 and length < solver.shift_count:
            length += 1
            starts = [longer for start in starts for longer in solver.search(start, length)]
        return starts

    def start(self):
        starts = self.split_work()
        self.tasks = multiprocessing.Queue()
        self.results = multiprocessing.Queue()
        # kazdy proces zapisuje jen do sve bunky, proto neni potreba zamek
        self.counts = multiprocessing.Array("q", self.process_count, lock=False)

        for start in starts:
            self.tasks.put(start)
        for _ in range(self.process_count):
            self.tasks.put(None)   # pro kazdy proces jedna znacka konce

        self.workers = []
        for index in range(self.process_count):
            worker = multiprocessing.Process(
                target=work, args=(index, self.config, self.tasks, self.results, self.counts), daemon=True)
            worker.start()
            self.workers.append(worker)

        self.collector = threading.Thread(target=self.collect, daemon=True)
        self.collector.start()

    # bezi ve vlakne hlavniho procesu a vybira nalezene rozpisy z fronty
    def collect(self):
        while True:
            working = any(worker.is_alive() for worker in self.workers)
            try:
                self.schedules.append(self.results.get(timeout=0.1))
            except queue.Empty:
                if not working:   # procesy skoncily a fronta je prazdna
                    break

    def wait(self):
        self.collector.join()

    def found(self):
        return sum(self.counts)