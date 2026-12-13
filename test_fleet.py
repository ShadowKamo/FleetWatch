import json
import threading
import unittest
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from fleet import Fleet
import server

class FleetTests(unittest.TestCase):
    def setUp(self): self.f=Fleet()

    def test_initial_population(self):
        s=self.f.summary()
        self.assertEqual(s["total"],500)
        self.assertEqual(sum(s[k] for k in ("online","offline","warning","restarting")),500)
        self.assertEqual(s["active_incidents"],3)
        self.assertEqual(s["availability"],99.6)

    def test_ack_and_recovery(self):
        f=self.f
        f.inject("M-0001","network")
        i=f.incidents[-1]
        self.assertEqual(f.machines["M-0001"].state,"offline")
        self.assertIsNone(f.machines["M-0001"].temp)
        f.acknowledge(i["id"])
        self.assertEqual(i["status"],"acknowledged")
        f.restart("M-0001")
        self.assertEqual(i["status"],"acknowledged")
        for _ in range(3): f.step()
        self.assertEqual(f.machines["M-0001"].state,"online")
        self.assertEqual(i["status"],"resolved")

    def test_duplicate_incident_prevention(self):
        f=self.f
        f.inject("M-0001","power")
        f.inject("M-0001","power")
        self.assertEqual(len([i for i in f.incidents if i["machine"]=="M-0001"]),1)

    def test_fault_transition(self):
        f=self.f
        f.inject("M-0001","network")
        f.inject("M-0001","thermal")
        self.assertEqual(f.machines["M-0001"].state,"warning")
        self.assertEqual([i["status"] for i in f.incidents if i["machine"]=="M-0001"],["resolved","open"])

    def test_history_bound(self):
        for _ in range(125): self.f.step()
        self.assertEqual(len(self.f.history),120)

    def test_report(self):
        self.assertIn("Unresolved incidents",self.f.report())
        self.assertIn("Synthetic equipment",self.f.report())

    def test_validation(self):
        with self.assertRaises(ValueError): self.f.inject("M-0001","bad")
        with self.assertRaises(KeyError): self.f.restart("unknown")
        with self.assertRaises(KeyError): self.f.acknowledge(-1)

class HttpTests(unittest.TestCase):
    def setUp(self):
        server.fleet=Fleet()
        self.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True)
        self.thread.start()
        self.base=f"http://127.0.0.1:{self.http.server_port}"

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()

    def get(self,path):
        with urlopen(self.base+path,timeout=5) as r: return r.read()

    def post(self,path,data):
        req=Request(self.base+path,data=json.dumps(data).encode(),headers={"Content-Type":"application/json"})
        with urlopen(req,timeout=5) as r: return json.load(r)

    def test_routes_and_actions(self):
        self.assertIn(b"FleetWatch",self.get("/"))
        self.assertIn(b"renderTable",self.get("/app.js"))
        self.assertIn(b".metric",self.get("/style.css"))
        self.assertEqual(json.loads(self.get("/api/state"))["summary"]["total"],500)
        self.assertTrue(self.post("/api/inject",{"machine":"M-0001","fault":"power"})["ok"])
        s=json.loads(self.get("/api/state"))
        self.assertEqual(s["machines"][0]["state"],"offline")
        self.assertTrue(self.post("/api/acknowledge",{"id":s["incidents"][0]["id"]})["ok"])
        self.assertTrue(self.post("/api/restart",{"machine":"M-0001"})["ok"])
        self.assertTrue(self.post("/api/threshold",{"value":84})["ok"])
        self.assertIn(b"Shift handoff",self.get("/api/report"))

    def test_invalid_requests(self):
        for path,data in [("/api/threshold",{"value":100}),("/api/restart",{"machine":"bad"}),("/api/inject",{"machine":"M-0001","fault":"bad"})]:
            with self.assertRaises(HTTPError) as e: self.post(path,data)
            self.assertEqual(e.exception.code,400)
        with self.assertRaises(HTTPError) as e: self.get("/missing")
        self.assertEqual(e.exception.code,404)

if __name__=="__main__": unittest.main()
