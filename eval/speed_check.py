"""How long real work takes, and how much memory it needs, with the real server, worker and models.

  python eval/speed_check.py        # about a minute and a half; needs the GPU to itself

Uses handwriting-style pages drawn by the demo, so reading times are for tidy pages of about 130 words.
Memory is the worker's peak physical footprint as macOS reports it, which includes GPU memory.
"""
import ctypes, io, json, pathlib, shutil, sys, tempfile, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tests"), str(ROOT / "tests/backend")]
import demo
from conftest import ESSAY, wait_for
from test_processes import Server, children

class Usage(ctypes.Structure):  # struct rusage_info_v4, from <sys/resource.h>
    _fields_ = [("uuid", ctypes.c_uint8 * 16), *((n, ctypes.c_uint64) for n in (
        "user_time system_time pkg_idle_wkups interrupt_wkups pageins wired_size resident_size phys_footprint proc_start_abstime proc_exit_abstime "
        "child_user_time child_system_time child_pkg_idle_wkups child_interrupt_wkups child_pageins child_elapsed_abstime diskio_bytesread diskio_byteswritten "
        "cpu_time_qos_default cpu_time_qos_maintenance cpu_time_qos_background cpu_time_qos_utility cpu_time_qos_legacy cpu_time_qos_user_initiated "
        "cpu_time_qos_user_interactive billed_system_time serviced_system_time logical_writes lifetime_max_phys_footprint instructions cycles billed_energy "
        "serviced_energy interval_max_phys_footprint runnable_time").split())]

def footprint(pid):
    u = Usage()
    if ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage(pid, 4, ctypes.byref(u)): return 0, 0
    return u.phys_footprint / 1e9, u.lifetime_max_phys_footprint / 1e9

def main():
    folder = pathlib.Path(tempfile.mkdtemp()); started = time.time(); s = Server(folder); out = {"start_seconds": round(time.time() - started, 1)}
    worker = children(s.process.pid)[0]
    def page(n):
        b = io.BytesIO(); demo.draw(ESSAY, demo.F + "Supplemental/Bradley Hand Bold.ttf", 44, n).save(b, "JPEG", quality=88); return (f"{n}.jpg", b.getvalue())
    def add(n, first=0): return s.http.post("/api/assignments", files=[("files", page(first + k)) for k in range(n)]).json()["id"]
    def until(a, *states):
        t = time.time(); assert wait_for(lambda: s.status(a) in states, 300), s.status(a); return round(time.time() - t, 1)
    try:
        a = add(1); out["first_page_seconds"] = until(a, "review", "failed")
        b = add(5, 1); out["five_pages_seconds"] = until(b, "review", "failed"); out["reading_peak_gb"] = round(footprint(worker)[1], 1)
        body = s.http.get(f"/api/assignments/{b}").json(); out["words"] = len(" ".join(p["text"] for p in body["page_list"]).split())
        for p in body["page_list"]: s.http.put(f"/api/assignments/{b}/pages/{p['id']}/checked", json={"words": [i for i, w in enumerate(p["reading"]["words"]) if w["u"]]})
        s.http.post(f"/api/assignments/{b}/confirm", json={"version": body["transcript_version"]}); out["report_seconds"] = until(b, "ready")
        t = time.time(); assert s.http.get(f"/api/assignments/{b}/report.pdf").status_code == 200; out["pdf_seconds"] = round(time.time() - t, 2)
        out["peak_gb"] = round(footprint(worker)[1], 1); out["after_report_gb"] = round(footprint(worker)[0], 1); out["server_gb"] = round(footprint(s.process.pid)[1], 2)
    finally: s.stop(); shutil.rmtree(folder, ignore_errors=True)
    (ROOT / "eval/results/speed.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))

if __name__ == "__main__": main()
