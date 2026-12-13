"""Deterministic, synthetic facility telemetry. No real equipment is contacted."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from collections import deque
import random

def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

@dataclass
class Machine:
    id: str
    site: str
    temp: float
    power: float
    latency: int
    state: str = "online"
    fault: str = ""
    reboot: int = 0

class Fleet:
    def __init__(self, count=500, seed=41, threshold=82):
        self.rng = random.Random(seed)
        self.threshold = threshold
        self.machines = {f"M-{i+1:04}": Machine(f"M-{i+1:04}", f"Site {i%5+1}", round(self.rng.uniform(59,73),1), 3.1, self.rng.randint(8,35)) for i in range(count)}
        self.history = deque(maxlen=120)
        self.incidents = []
        self.events = deque(maxlen=300)
        self.tick = 0
        for i, fault in [(3,"thermal"),(37,"network"),(81,"power")]:
            if i < count:
                self.inject(list(self.machines)[i], fault)
        self.step()

    def log(self, message):
        self.events.appendleft({"time":utc(),"message":message})

    def inject(self, mid, fault):
        if fault not in ("thermal","network","power"):
            raise ValueError("Unknown fault")
        m = self.machines[mid]
        if m.reboot:
            raise ValueError("Machine is restarting")
        m.fault = fault
        self.evaluate(m)
        self.log(f"{mid}: injected {fault} fault")

    def evaluate(self,m):
        if m.fault == "thermal":
            m.temp = max(m.temp if m.temp is not None else 65, 89); m.power = 3.1; m.latency = 20
        if m.fault in ("network","power"):
            m.state = "offline"
            m.power = 0 if m.fault == "power" else None
            m.latency = None
            m.temp = None
        elif m.reboot:
            m.state = "restarting"
            m.temp = m.power = m.latency = None
        else:
            m.state = "warning" if m.temp >= self.threshold else "online"
        reason = ("Connectivity lost" if m.fault == "network" else "Power failure" if m.fault == "power" else "Temperature above threshold" if m.state == "warning" else None)
        active = [i for i in self.incidents if i["machine"]==m.id and i["status"]!="resolved"]
        for i in active:
            if i["reason"] != reason and not m.reboot:
                i["status"]="resolved"
                i["resolved"]=utc()
                self.log(f'{m.id}: resolved incident #{i["id"]}')
        if reason and not any(i["reason"]==reason for i in active):
            self.incidents.append({"id":len(self.incidents)+1,"machine":m.id,"site":m.site,"reason":reason,"severity":"critical" if m.state=="offline" else "warning","status":"open","opened":utc(),"acknowledged":None,"resolved":None})
            self.log(f"{m.id}: {reason}")

    def restart(self, mid):
        m = self.machines[mid]
        if m.reboot:
            raise ValueError("Machine already restarting")
        m.fault = ""
        m.reboot = 3
        self.evaluate(m)
        self.log(f"{mid}: simulated restart requested")

    def acknowledge(self, iid):
        i = next((i for i in self.incidents if i["id"]==iid),None)
        if i is None: raise KeyError(iid)
        if i["status"] != "open": raise ValueError("Incident is not open")
        i["status"]="acknowledged"
        i["acknowledged"]=utc()
        self.log(f'Incident #{iid} acknowledged')

    def step(self):
        self.tick += 1
        for m in self.machines.values():
            if m.reboot:
                m.reboot -= 1
            if not m.reboot and m.fault not in ("network","power"):
                m.temp = round(max(48,min(90,(m.temp if m.temp is not None else 65)*.92+65*.08+self.rng.uniform(-1.4,1.4))),1)
                m.power = round(self.rng.uniform(2.8,3.4),2)
                m.latency = self.rng.randint(8,35)
            self.evaluate(m)
        summary = self.summary()
        self.history.append({"tick":self.tick, **summary})

    def summary(self):
        states = {s:0 for s in ("online","warning","offline","restarting")}
        for m in self.machines.values(): states[m.state]+=1
        temps = [m.temp for m in self.machines.values() if m.temp is not None]
        powers = [m.power for m in self.machines.values() if m.power is not None]
        return {**states,"total":len(self.machines),"availability":round(100*(states["online"]+states["warning"])/len(self.machines),1),"mean_temp":round(sum(temps)/len(temps),1) if temps else None,"power_kw":round(sum(powers),1),"active_incidents":sum(i["status"]!="resolved" for i in self.incidents)}

    def snapshot(self):
        return {"time":utc(),"threshold":self.threshold,"summary":self.summary(),"machines":[asdict(m) for m in self.machines.values()],"incidents":list(reversed(self.incidents)),"history":list(self.history),"events":list(self.events)}

    def report(self):
        s=self.summary()
        lines=["# FleetWatch | Shift handoff",f"Generated: {utc()}", "Synthetic equipment simulation; this is not production telemetry.", "",f"Fleet: {s['total']} | Availability: {s['availability']}% | Active incidents: {s['active_incidents']}","", "## Unresolved incidents"]
        lines += [f"- #{i['id']} {i['machine']} ({i['site']}): {i['reason']} [{i['status']}] since {i['opened']}" for i in self.incidents if i["status"]!="resolved"] or ["- None"]
        lines += ["","## Recent activity"]+[f"- {e['time']} {e['message']}" for e in list(self.events)[:30]]
        return "\n".join(lines)+"\n"
