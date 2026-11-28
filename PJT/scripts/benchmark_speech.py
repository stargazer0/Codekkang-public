"""
말로 설명하기 채점 벤치마크: 규칙 기반 · 기본 Qwen · 튜닝한 Qwen 이 '사람 채점'과 얼마나 비슷한지 숫자로 비교한다.
(발표자료 05 TECH '튜닝 벤치마크': 설명 답안 30~50개를 각각 채점하고 사람 채점과의 일치도 비교)

1) 답안 모으기: 사이트에서 쌓인 답안을 CSV로 뽑는다 (human_score 칸은 비어 있음)
    python scripts/benchmark_speech.py export --out bench.csv --limit 50

2) 사람 채점: bench.csv 를 엑셀로 열어 human_score(0~100) 칸을 채운다.
   (여러 명이 채점했다면 평균을 넣는다)

3) 비교 실행: --engine 을 여러 번 줄 수 있다.  이름=AI주소|모델이름
    python scripts/benchmark_speech.py run bench.csv ^
        --engine rule ^
        --engine "base=http://학과서버:8000/v1|Qwen/Qwen2.5-Coder-7B-Instruct" ^
        --engine "tuned=http://학과서버:8001/v1|kkang-qwen-tuned" ^
        --out-json bench_result.json

지표: MAE(평균 점수 차, 낮을수록 좋음) · 10점 이내 일치율 · 등급(S/A/B/C) 일치율 · 피어슨 상관계수(높을수록 좋음)
     · 대체 횟수(AI 실패로 규칙 기반이 채점한 수) · 평균 응답 시간
"""
import argparse
import csv
import dataclasses
import json
import math
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app import config, storage  # noqa: E402
from app.coach import SPEECH_BY_ID, RuleBasedCoach  # noqa: E402

FIELDS = ["id", "topic_id", "topic_title", "transcript", "duration_sec", "human_score", "site_score", "site_engine"]


def grade(score: float) -> str:
    return "S" if score >= 90 else "A" if score >= 75 else "B" if score >= 55 else "C"


def cmd_export(args) -> int:
    conn = storage.connect()
    try:
        rows = conn.execute("SELECT id, topic_id, transcript, score, engine FROM speech_log ORDER BY id DESC LIMIT ?",
                            (args.limit,)).fetchall()
    finally:
        conn.close()
    with open(args.out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            topic = SPEECH_BY_ID.get(r["topic_id"], {})
            w.writerow({"id": r["id"], "topic_id": r["topic_id"], "topic_title": topic.get("title", ""),
                        "transcript": r["transcript"], "duration_sec": "", "human_score": "",
                        "site_score": r["score"], "site_engine": r["engine"]})
    print(f"{len(rows)}개 답안을 {args.out} 에 저장했어요. human_score 칸을 채운 뒤 run 하세요.")
    return 0


def make_engine(spec: str):
    if spec == "rule":
        return "rule", RuleBasedCoach()
    name, _, rest = spec.partition("=")
    url, _, model = rest.partition("|")
    if not (name and url and model):
        raise SystemExit(f"--engine 형식이 틀렸어요: {spec!r}  (예: base=http://서버:8000/v1|Qwen/Qwen2.5-Coder-7B-Instruct)")
    from app.ai.coach import LLMCoach
    settings = dataclasses.replace(config.AI, engine="llm", base_url=url.rstrip("/"), model=model, temperature=0.0)
    return name, LLMCoach(settings)


def pearson(xs, ys):
    n = len(xs)
    if n < 2:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return None if not sx or not sy else sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def cmd_run(args) -> int:
    with open(args.csv, encoding="utf-8-sig") as f:
        items = [r for r in csv.DictReader(f) if str(r.get("human_score", "")).strip()]
    items = [r for r in items if r["topic_id"] in SPEECH_BY_ID]
    if not items:
        print("human_score 가 채워진 답안이 없어요.")
        return 1
    print(f"답안 {len(items)}개로 비교합니다.\n")

    results = {}
    for spec in args.engine:
        name, engine = make_engine(spec)
        human, pred, rows, fallbacks, secs = [], [], [], 0, 0.0
        for r in items:
            t = time.time()
            res = engine.evaluate_speech(SPEECH_BY_ID[r["topic_id"]], r["transcript"], float(r.get("duration_sec") or 0))
            secs += time.time() - t
            if name != "rule" and str(res.get("engine", "")).startswith("rule"):
                fallbacks += 1
            h = float(r["human_score"])
            human.append(h)
            pred.append(res["score"])
            rows.append({"id": r["id"], "human": h, "pred": res["score"], "engine": res.get("engine")})
            print(f"\r  {name}: {len(pred)}/{len(items)}", end="", flush=True)
        print()
        diffs = [abs(a - b) for a, b in zip(human, pred)]
        r_val = pearson(human, pred)
        results[name] = {
            "n": len(items),
            "mae": round(sum(diffs) / len(diffs), 2),
            "within10": round(100 * sum(d <= 10 for d in diffs) / len(diffs), 1),
            "grade_agree": round(100 * sum(grade(a) == grade(b) for a, b in zip(human, pred)) / len(diffs), 1),
            "pearson": None if r_val is None else round(r_val, 3),
            "fallbacks": fallbacks,
            "avg_sec": round(secs / len(items), 2),
            "rows": rows,
        }

    print(f"\n{'엔진':<10}{'MAE↓':>8}{'10점이내%':>11}{'등급일치%':>11}{'상관계수↑':>11}{'대체':>6}{'초/건':>8}")
    for name, m in results.items():
        pr = "-" if m["pearson"] is None else f"{m['pearson']:.3f}"
        print(f"{name:<10}{m['mae']:>8}{m['within10']:>11}{m['grade_agree']:>11}{pr:>11}{m['fallbacks']:>6}{m['avg_sec']:>8}")
    if args.out_json:
        with open(args.out_json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"\n자세한 결과: {args.out_json}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="말로 설명하기 채점 벤치마크")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ex = sub.add_parser("export", help="speech_log 답안을 CSV로 뽑기")
    ex.add_argument("--out", default="bench.csv")
    ex.add_argument("--limit", type=int, default=50)
    rn = sub.add_parser("run", help="엔진별 채점 결과를 사람 채점과 비교")
    rn.add_argument("csv")
    rn.add_argument("--engine", action="append", default=[], help="rule 또는 이름=AI주소|모델 (여러 번 가능)")
    rn.add_argument("--out-json")
    args = ap.parse_args()
    if args.cmd == "run" and not args.engine:
        args.engine = ["rule"]
    return cmd_export(args) if args.cmd == "export" else cmd_run(args)


if __name__ == "__main__":
    sys.exit(main())
