import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone

key = bytes.fromhex(open("files/key.hex").read().strip())


def canon(r):
    epoch = int(datetime.fromisoformat(r["issued_at"].replace("Z", "+00:00")).timestamp())
    qty4 = f'{r["qty"]:04d}'
    return "|".join([r["unit"], r["item"], qty4, r["dest"], str(epoch), r["ref"]])


def tag_of(r):
    return hmac.new(key, canon(r).encode(), hashlib.sha256).hexdigest()


records = [json.loads(l) for l in open("files/orders.jsonl")]
by_ref = {r["ref"]: r for r in records}

mismatches = []
for r in records:
    t = tag_of(r)
    if t != r["tag"]:
        mismatches.append((r, t))
print("全桁不一致の件数:", len(mismatches))

log_lines = [l for l in open("files/verify.debug.log") if not l.startswith("#")]
for line in log_lines:
    parts = line.split()
    ts, ref, exp, got, result = parts
    exp_b64 = exp.split("=", 1)[1]
    got_b64 = got.split("=", 1)[1]
    result = result.split("=", 1)[1]
    r = by_ref.get(ref)
    if r is None:
        print(ref, "not found in orders.jsonl")
        continue
    correct_tag = tag_of(r)
    correct_tag_bytes = bytes.fromhex(correct_tag)
    short_len = len(base64.b64decode(exp_b64 + "=="))
    correct_short = base64.b64encode(correct_tag_bytes[:short_len]).decode()
    full_match = correct_tag == r["tag"]
    print(ref, "result=", result, "full_tag_match=", full_match,
          "recorded_tag_short=", base64.b64encode(bytes.fromhex(r["tag"])[:short_len]).decode(),
          "computed_correct_short=", correct_short, "log_expected=", exp_b64, "log_got=", got_b64)

print()
print("=== 全桁不一致レコードのうち、短縮MACだけ一致するものを探す ===")
# 短縮MACの長さはログ例から2バイト(先頭4 hex桁)と判明
SHORT_LEN = 2
for r, correct_tag in mismatches:
    correct_short = bytes.fromhex(correct_tag)[:SHORT_LEN]
    record_short = bytes.fromhex(r["tag"])[:SHORT_LEN]
    if correct_short == record_short:
        print("偽造候補 ref=", r["ref"], "qty=", r["qty"], "unit=", r["unit"],
              "recorded_tag=", r["tag"], "correct_tag=", correct_tag)
