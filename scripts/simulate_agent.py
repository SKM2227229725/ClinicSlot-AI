"""End-to-end check WITHOUT WhatsApp: plays the Kipps agent by calling the same HTTP functions it will call.

Run the backend first (with CELERY_TASK_ALWAYS_EAGER=true so follow-ups run inline), then:
    python scripts/simulate_agent.py --key <AGENT_API_KEY>
Scenario: A books -> B and C join waitlist -> A cancels -> B and C accept at the same instant.
Expected: exactly one BOOKED, one SLOT_TAKEN. Exit code 0 only if every expectation held.
"""
import argparse
import random
import sys
import threading

import requests


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--key", required=True, help="AGENT_API_KEY from backend/.env")
    ap.add_argument("--doctor", default="anita")
    a = ap.parse_args()
    headers = {"X-Agent-Key": a.key, "Content-Type": "application/json"}

    def call(fn, **body):
        r = requests.post(f"{a.base}/api/agent/{fn}", json=body, headers=headers, timeout=20)
        r.raise_for_status()
        return r.json()

    failures = []

    def expect(label, cond, detail=""):
        print(("PASS  " if cond else "FAIL  ") + label + (f"  -> {detail}" if detail and not cond else ""))
        if not cond:
            failures.append(label)

    phone = lambda: "9" + "".join(random.choice("0123456789") for _ in range(9))
    A, B, C = phone(), phone(), phone()

    r = call("get_available_slots", phone=A, name="Asha (sim)", doctor=a.doctor, time_phrase="subah")
    expect("1. agent can list free morning slots", r["success"], r)
    if not r["success"]:
        sys.exit("No slots. Did you run `python manage.py seed_demo`?")
    slot = r["data"]["doctors"][0]["slots"][0]
    print(f"      using slot {slot['label']}")

    r = call("book_appointment", phone=A, name="Asha (sim)", doctor=a.doctor, slot_start=slot["start"])
    expect("2. A books the slot", r["success"] and r["code"] == "BOOKED", r)

    r = call("book_appointment", phone=B, name="Bhavna (sim)", doctor=a.doctor, slot_start=slot["start"])
    expect("3. B cannot take the same slot (SLOT_TAKEN + alternatives)", (not r["success"]) and r["code"] == "SLOT_TAKEN" and r["data"]["alternatives"], r)

    day = slot["start"][:10]  # YYYY-MM-DD -> dd/mm for the resolver
    dd_mm = f"{day[8:10]}/{day[5:7]}"
    for who, name in ((B, "Bhavna (sim)"), (C, "Chetan (sim)")):
        r = call("join_waitlist", phone=who, name=name, doctor=a.doctor, date_phrase=dd_mm, part_of_day="morning")
        expect(f"4. {name} joins the waitlist", r["success"], r)

    r = call("cancel_appointment", phone=A)
    expect("5. A cancels (slot is freed and offered automatically)", r["success"] and r["code"] == "CANCELLED", r)

    results = {}

    def accept(who):
        try:
            results[who] = call("accept_slot_offer", phone=who)
        except Exception as exc:
            results[who] = {"success": False, "code": f"ERROR:{exc.__class__.__name__}", "message": str(exc), "data": {}}

    threads = [threading.Thread(target=accept, args=(w,)) for w in (B, C)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    codes = sorted(v["code"] for v in results.values())
    expect("6. simultaneous accepts: exactly one BOOKED and one SLOT_TAKEN", codes == ["BOOKED", "SLOT_TAKEN"], results)
    loser = next((v for v in results.values() if v["code"] == "SLOT_TAKEN"), None)
    expect("7. the loser is given alternative slots", bool(loser and loser["data"]["alternatives"]), loser)

    r = call("request_human", phone=C, reason="emergency", summary="simulated: patient reports chest pain")
    expect("8. escalation is recorded", r["success"] and r["code"] == "ESCALATED", r)

    print("\nOpen the dashboard now: Slot offers (ACCEPTED/LOST), Escalations, Automation log, Agent calls.")
    print("RESULT:", "ALL CHECKS PASSED" if not failures else f"{len(failures)} CHECK(S) FAILED")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
