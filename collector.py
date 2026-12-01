import psutil
import time

class Collector:
    def __init__(self):
        self.previous = {}
        self.samples = {}
        psutil.cpu_percent(None)

    def sample(self):
        now = time.monotonic()
        memory = psutil.virtual_memory()
        count = psutil.cpu_count() or 1
        rows, current, history = [], {}, {}
        for p in psutil.process_iter(['pid','name','create_time','memory_info','cpu_times','username','status','exe']):
            try:
                i = p.info
                if not i['pid'] or not i['cpu_times'] or not i['memory_info'] or i['create_time'] is None:
                    continue
                key = (i['pid'], i['create_time'])
                total = i['cpu_times'].user + i['cpu_times'].system
                old = self.previous.get(key)
                cpu = None if old is None else max(0, min(100, 100*(total-old[0])/max(now-old[1],.001)/count))
                current[key] = (total, now)
                samples = (self.samples.get(key, []) + ([cpu] if cpu is not None else []))[-5:]
                history[key] = samples
                rows.append(dict(pid=i['pid'], name=i['name'] or 'unknown', created=i['create_time'], ram_mb=i['memory_info'].rss/1048576, cpu=cpu, samples=samples, user=i['username'], status=i['status'], exe=i['exe']))
            except (psutil.Error, OSError, TypeError):
                continue
        self.previous, self.samples = current, history
        return rows, dict(cpu=psutil.cpu_percent(None), ram=memory.percent, total_mb=memory.total/1048576, used_mb=memory.used/1048576)
