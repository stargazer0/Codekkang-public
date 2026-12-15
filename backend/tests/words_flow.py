"""Exercise v0.5 learning records on the disposable Compose stack."""

from urllib.parse import quote

from backend.tests.check_demo_migration import require_test_project
from backend.tests.demo_flow import Client
from backend.tests.explanation_flow import web_port
from backend.tests.placement_flow import register


def run():
    require_test_project()
    port = web_port()
    learner, credentials = register(port)
    other, _ = register(port)
    catalog = learner.request("GET", "/api/vocab")
    word = next(w for w in catalog["words"] if w["term"] == "스택")
    assert word["progress"] is None
    body = {"term": "private-token", "meaning": "내가 직접 적은 뜻", "note": "보충 예시", "source": "단어장"}
    custom = learner.request("POST", "/api/vocab/custom", body)["word"]
    custom_id = custom["id"]
    learner.request("POST", "/api/vocab/custom", body, status=409)
    assert other.request("GET", "/api/vocab/lookup?q=private-token")["match"] is None
    other.request("POST", f"/api/vocab/{custom_id}/review", {"known": True}, status=404)
    mastered = learner.request("POST", f"/api/vocab/{custom_id}/review", {"known": True})
    assert mastered["first_mastered"] and mastered["attendance"]["rewards"]["exp"] == 25
    assert not learner.request("POST", f"/api/vocab/{custom_id}/review", {"known": True})["first_mastered"]
    term = "CI 데크 표본"
    ai_word = learner.request("POST", "/api/vocab/custom", {
        "term": term, "note": "비공개 메모", "source": "개인 프로젝트",
    })
    assert ai_word["generated"] and ai_word["word"]["meaning"] == "양끝에서 값을 넣거나 빼는 자료구조예요."
    assert other.request("GET", f"/api/vocab/lookup?q={quote(term)}")["match"] is None
    quiz = learner.request("GET", f"/api/vocab/{word['id']}/quiz")
    correct = quiz["options"].index(word["term"])
    wrong = learner.request("POST", "/api/quiz/check", {"ref": quiz["ref"], "choice": (correct + 1) % 4})
    assert not wrong["correct"] and wrong["vocab_added"][0]["id"] == word["id"]
    [note] = learner.request("GET", "/api/wrong-notes")
    assert not note["is_resolved"] and note["detail"]["answer"] == word["term"]
    memo = f"/api/wrong-notes/{note['id']}/memo"
    other.request("POST", memo, {"memo": "other"}, status=404)
    learner.request("POST", memo, {"memo": "복습해야 할 내용"})
    assert learner.request("POST", "/api/quiz/check", {"ref": quiz["ref"], "choice": correct})["first_clear"]
    speech = {"topic_id": "sp_stack", "transcript": "스택은 후입선출 구조입니다.", "duration_sec": 6}
    for _ in range(2):
        grade = learner.request("POST", "/api/speech/evaluate", speech)
        assert grade["engine"] == "ai"
        assert grade["score"] == sum(row["score"] for row in grade["breakdown"].values())
    assert other.request("GET", "/api/speech/history") == []
    assert other.request("GET", "/api/wrong-notes") == []
    new_session = Client(port)
    new_session.request("POST", "/api/auth/login", credentials)
    [note] = new_session.request("GET", "/api/wrong-notes")
    assert note["is_resolved"] and note["memo"] == "복습해야 할 내용"
    words = {w["id"]: w for w in new_session.request("GET", "/api/vocab")["words"]}
    assert words[custom_id]["progress"]["box"] == catalog["mastered_box"]
    assert words[word["id"]]["progress"]["box"] == 1 and words[word["id"]]["wrong"]["count"] == 1
    history = new_session.request("GET", "/api/speech/history?topic_id=sp_stack")
    assert len(history) == 2 and history[0]["id"] > history[1]["id"]
    assert new_session.request("GET", "/api/speech/history?topic_id=sp_queue") == []
    print("Custom vocabulary, quiz recovery and personal speech history verified.")


if __name__ == "__main__":
    run()
