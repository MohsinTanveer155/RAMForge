"""Host counters and a bounded history for live gauges."""

from collections import deque

import psutil

from hardware import cpu_ids


class Telemetry:
    def __init__(self):
        self.ids = cpu_ids()
        self.cpu = deque(maxlen=60)
        self.ram = deque(maxlen=60)
        psutil.cpu_percent(percpu=True)

    def sample(self):
        raw = psutil.cpu_percent(percpu=True)
        loads = [raw[i] if i < len(raw) else 0 for i in self.ids]
        memory = psutil.virtual_memory()
        self.cpu.append(sum(loads) / len(loads))
        self.ram.append(memory.percent)
        return loads, memory
