# 평가용 200건(out/eval.jsonl)을 학생 모델로 채점해 교사·확정 판정과 비교한다 (RunPod 에서 실행)
# 사용: TEACHER_URL=http://127.0.0.1:8081 python3 evaluate.py 이름     결과: out/eval_<이름>.json
#   판정 정확도   : 확정 판정(테스트 결과로 정한 정답·오류·의도와 다름)과 같은 비율
#   오탐률        : 확정 판정이 "오류"인데 "정답"이라고 한 비율 (지금 서비스에서 가장 위험한 실수)
#   교사 일치     : 27B 교사 판정과 같은 비율
#   점수 차이     : 교사 점수와의 평균 절대 차이
#   형식 통과율   : 서비스 형식 검사(sp.check)를 첫 시도에 통과한 비율
#   응답 시간     : 동시 요청 없이 한 건씩 보낸 20건의 평균
import json, os, sys, time
import datagen as dg
import service_prompts as sp


def main(name):
    rows = [json.loads(l) for l in open(os.path.join(dg.OUT, "eval.jsonl"), encoding="utf-8")]
    res = [None] * len(rows)

    def one(i):
        r = rows[i]["req"]
        messages, temp, max_tokens = sp.build(r)
        t0 = time.time()
        text, finish = dg.chat(messages, temp, max_tokens)
        o = dg.parse(text)
        first_ok = finish != "length" and sp.check("grade", o, r) is None
        if not first_ok:
            o, _ = dg.ask(r)
        res[i] = {"first_ok": first_ok, "out": o, "sec": time.time() - t0}

    dg.pool(one, list(range(len(rows))), "평가 " + name)
    # 응답 시간은 한 건씩 따로 잰다 (동시 처리하면 느려 보여서)
    lat = []
    for row in rows[:20]:
        messages, temp, max_tokens = sp.build(row["req"])
        t0 = time.time()
        dg.chat(messages, temp, max_tokens)
        lat.append(time.time() - t0)

    n = len(rows)
    acc = sum(1 for row, x in zip(rows, res) if x["out"] and x["out"]["verdict"] == row["meta"]["truth"])
    wrong = [i for i, row in enumerate(rows) if row["meta"]["truth"] == "오류"]
    fp = sum(1 for i in wrong if res[i]["out"] and res[i]["out"]["verdict"] == "정답")
    teacher = [json.loads(row["messages"][-1]["content"]) for row in rows]
    agree = sum(1 for t, x in zip(teacher, res) if x["out"] and x["out"]["verdict"] == t["verdict"])
    diffs = [abs(x["out"]["score"] - t["score"]) for t, x in zip(teacher, res) if x["out"]]
    by_truth = {}
    for row, x in zip(rows, res):
        k = row["meta"]["truth"]
        a, b = by_truth.get(k, (0, 0))
        by_truth[k] = (a + (1 if x["out"] and x["out"]["verdict"] == k else 0), b + 1)
    summary = {
        "모델": name, "건수": n,
        "판정 정확도": round(100 * acc / n, 1),
        "오탐률(오류를 정답으로)": round(100 * fp / max(1, len(wrong)), 1),
        "교사 일치": round(100 * agree / n, 1),
        "점수 차이(평균)": round(sum(diffs) / max(1, len(diffs)), 1),
        "형식 통과율(첫 시도)": round(100 * sum(1 for x in res if x["first_ok"]) / n, 1),
        "실패(형식 2회 실패)": sum(1 for x in res if not x["out"]),
        "응답 시간(초, 한 건씩)": round(sum(lat) / len(lat), 1),
        "판정별 정확도": {k: "%d/%d" % v for k, v in by_truth.items()},
    }
    json.dump({"summary": summary, "results": res}, open(os.path.join(dg.OUT, "eval_%s.json" % name), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    dg.log(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
