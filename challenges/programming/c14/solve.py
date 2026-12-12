#!/usr/bin/env python3
# c14: 調達計画の最適化。焼きなまし（違反にペナルティ）で J を最小化する。z3 は遅すぎた（notes.md）
# usage: python -I solve.py [秒]       → work/solution.json を作り、ローカル採点を表示
#        python -I solve.py --submit   → work/solution.json を判定 API に POST
import json, math, os, random, sys, time, urllib.request

H = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(H, "files/input.json")))
m, tasks, cons = d["meta"], d["tasks"], d["constraints"]
ids = [t["id"] for t in tasks]
T = {t["id"]: t for t in tasks}
OPT = {t["id"]: {o["id"]: o for o in t["options"] if o["quality"] >= m["quality_min_task"]} for t in tasks}
mult = {t["id"]: (m["om_years"] if t["phase"] == "om" else 1) for t in tasks}
order = []  # トポロジカル順
seen = set()
def visit(j):
    if j in seen: return
    seen.add(j)
    for p in T[j]["prereq"]: visit(p)
    order.append(j)
for j in ids: visit(j)

def evaluate(a):
    fin = {}
    for j in order:
        fin[j] = max((fin[p] for p in T[j]["prereq"]), default=0) + OPT[j][a[j]]["duration"]
    ms = max(fin.values())
    C = W = 0.0
    for j in ids:
        o = OPT[j][a[j]]; c = o["cost"] * mult[j]; C += c; W += c * o["quality"]
    viol = 0
    for c in cons:
        x = a[c["task_a"]] == c["option_a"]; y = a[c["task_b"]] == c["option_b"]
        if (c["type"] == "conflict" and x and y) or (c["type"] == "requires" and x and not y): viol += 1
    J = C + m["lambda_penalty"] * max(0, m["quality_min_avg"] - W / C)
    feas = viol == 0 and C <= m["budget"] and ms <= m["deadline_months"]
    pen = J + 5000 * viol + 50 * max(0, C - m["budget"]) + 2000 * max(0, ms - m["deadline_months"])
    return pen, feas, J, C, W / C, ms, viol

if "--submit" in sys.argv:
    out = os.path.join(H, "work/solution.json")
    req = urllib.request.Request("http://programming-01.ctfd.contest/submit", data=open(out, "rb").read(),
                                 headers={"Content-Type": "application/json"})
    try:
        print(urllib.request.urlopen(req, timeout=20).read().decode())
    except urllib.error.HTTPError as e:
        print(e.code, e.read().decode())
    sys.exit()

limit = float(sys.argv[1]) if len(sys.argv) > 1 else 60
random.seed(1)
best = None
t0 = time.time()
while time.time() - t0 < limit:
    a = {j: random.choice(list(OPT[j])) for j in ids}
    cur = evaluate(a); temp = 3000.0
    for it in range(60000):
        j = random.choice(ids); old = a[j]
        a[j] = random.choice(list(OPT[j]))
        if random.random() < 0.3:  # 2タスク同時に変える（制約の連鎖を越えるため）
            j2 = random.choice(ids); old2 = a[j2]; a[j2] = random.choice(list(OPT[j2]))
        else:
            j2 = None
        new = evaluate(a)
        if new[0] <= cur[0] or random.random() < math.exp((cur[0] - new[0]) / temp):
            cur = new
            if new[1] and (best is None or new[2] < best[0][2]):
                best = (new, dict(a)); print(f"J={new[2]:.2f} C={new[3]:.0f} q={new[4]:.3f} ms={new[5]}", flush=True)
        else:
            a[j] = old
            if j2: a[j2] = old2
        temp = max(1.0, temp * 0.9998)
print("best", best[0])
os.makedirs(os.path.join(H, "work"), exist_ok=True)
json.dump({"assignment": best[1]}, open(os.path.join(H, "work/solution.json"), "w"))
