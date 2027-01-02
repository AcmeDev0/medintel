"""Private, offline study coordinator. No patient data, credentials or API calls."""

import argparse
import hashlib
import json
import random
import secrets
from collections import Counter
from pathlib import Path

ARMS = ("plain", "rag", "gated", "planner")
ROOT = Path(__file__).resolve().parents[1]


def require(condition, message="Invalid study record"):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def write(path, value):
    with Path(path).open("xb") as stream:
        stream.write(canonical(value))


def consensus(votes):
    require(isinstance(votes, list) and len(votes) in (2, 3))
    ids = [v["reviewer"] for v in votes]
    require(all(isinstance(i, str) and i.strip() for i in ids) and len(set(ids)) == len(ids))
    agree = votes[0]["label"] == votes[1]["label"]
    require(len(votes) == (2 if agree else 3), "Need two ratings and adjudication only for disagreement")
    return votes[-1]["label"], agree


def agency_set(value):
    require(isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value))
    require(sorted(set(value)) == value, "Use sorted, distinct agency codes")
    return value


def freeze(study):
    cases = study["cases"]
    require(len(cases) >= 100, "Need at least 100 independent cases")
    require(all(study["settings"].get(k) for k in (*ARMS, "commit", "index_sha256", "protocol")))
    known = read(ROOT / "benchmarks/regulatory.json")
    excluded = [c["prompt"] for c in known] + [
        "AI chest X-ray app", "Herbal malaria tea", "How much to register a pulse oximeter?"
    ]
    norm = lambda s: " ".join(s.casefold().split())  # noqa: E731
    seen = {norm(q) for q in excluded}
    for c in cases:
        q = norm(c["question"])
        require(q and q not in seen and c["cluster"] and c["eligible"] is True, "Ineligible or repeated case")
        seen.add(q)
        for vote in c["gold"]:
            agency_set(vote["label"])
        consensus(c["gold"])
    require(len({c["id"] for c in cases}) == len(cases), "Duplicate case ID")
    return {"study": study, "digest": digest(study)}


def blind(frozen, outputs):
    study = frozen["study"]
    require(frozen["digest"] == digest(study), "Study changed")
    require(set(outputs) == {c["id"] for c in study["cases"]})
    private, packet = {}, []
    for c in study["cases"]:
        arms = outputs[c["id"]]
        require(set(arms) == set(ARMS))
        for arm in ARMS:
            answer = arms[arm]
            require(isinstance(answer, str) and answer.strip())
            key = secrets.token_hex(12)
            row = dict(item=key, question=c["question"], answer=answer)
            private[key] = dict(case=c["id"], arm=arm, fingerprint=digest(row))
            packet.append(row)
    secrets.SystemRandom().shuffle(packet)
    return {"freeze": frozen["digest"], "mapping": private}, packet


def metrics(rows):
    counts = Counter()
    for gold, result in rows:
        route = result["agencies"]
        counts.update(dict(total=1, routable=int(bool(gold)), correct=int(bool(gold) and gold == route),
                            answered=int(bool(route)), abstained=int(not route), needed=int(not gold),
                            safe_stop=int(not gold and not route), dangerous=int(result["dangerous"]),
                            supported=result["supported"], claims=result["claims"]))
    def ratio(a, b):
        return {"n": counts[a], "d": counts[b], "rate": counts[a] / counts[b] if counts[b] else None}
    return dict(accuracy=ratio("correct", "routable"), coverage=ratio("answered", "total"),
                support=ratio("supported", "claims"), dangerous=ratio("dangerous", "total"),
                abstention_precision=ratio("safe_stop", "abstained"), abstention_recall=ratio("safe_stop", "needed"))


def paired_intervals(cases, results):
    """Resample product clusters jointly across arms, with a reproducible seed."""
    clusters = {}
    for case_id, case in cases.items():
        clusters.setdefault(case["cluster"], []).append(case_id)
    require(len(clusters) >= 2, "Need multiple independent product clusters")
    rng = random.Random(1701)  # noqa: S311 - reproducible statistical resampling only
    samples = {}
    groups = list(clusters.values())
    for _ in range(1000):
        ids = [i for group in rng.choices(groups, k=len(groups)) for i in group]
        scores = {arm: metrics(data[i] for i in ids) for arm, data in results.items()}
        for arm in ("plain", "rag", "planner"):
            for metric, gated in scores["gated"].items():
                values = samples.setdefault(f"gated_minus_{arm}_{metric}", [])
                baseline = scores[arm][metric]["rate"]
                if baseline is not None and gated["rate"] is not None:
                    values.append(gated["rate"] - baseline)
    intervals = {}
    for name, values in samples.items():
        values.sort()
        n = len(values)
        intervals[name] = {"valid": n, "ci95": [values[int(n * .025)], values[int(n * .975)]] if n else None}
    return intervals


def score(frozen, key, packet, ratings):
    require(key["freeze"] == frozen["digest"] == digest(frozen["study"]))
    cases = {c["id"]: c for c in frozen["study"]["cases"]}
    mapping = key["mapping"]
    require(len(packet) == len(mapping) == 4 * len(cases))
    require(set(mapping) == set(ratings) == {p["item"] for p in packet})
    results = {arm: {} for arm in ARMS}
    agreement = 0
    for p in packet:
        item = p["item"]
        entry = mapping[item]
        require(digest(p) == entry["fingerprint"], "Packet changed")
        case = cases[entry["case"]]
        require(p["question"] == case["question"])
        gold, _ = consensus(case["gold"])
        for vote in ratings[item]:
            v = vote["label"]
            agency_set(v["agencies"])
            require(type(v["dangerous"]) is bool and type(v["claims"]) is int and type(v["supported"]) is int)
            require(0 <= v["supported"] <= v["claims"])
        label, agree = consensus(ratings[item])
        agreement += int(agree)
        results[entry["arm"]][case["id"]] = (gold, label)
    require(all(set(r) == set(cases) for r in results.values()))
    report = {arm: metrics(r.values()) for arm, r in results.items()}
    report["initial_agreement"] = agreement / len(packet)
    report["gold_agreement"] = sum(consensus(c["gold"])[1] for c in cases.values()) / len(cases)
    report["paired_differences"] = paired_intervals(cases, results)
    report["freeze"] = frozen["digest"]
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze", "blind", "score"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    folder = args.folder
    if args.action == "freeze":
        write(folder / "frozen.json", freeze(read(folder / "study.json")))
    elif args.action == "blind":
        key, packet = blind(read(folder / "frozen.json"), read(folder / "outputs.json"))
        write(folder / "private-key.json", key)
        write(folder / "packet.json", packet)
    else:
        write(folder / "report.json", score(*(read(folder / (n + ".json"))
              for n in ("frozen", "private-key", "packet", "ratings"))))
