"""Verify atomic M4 publication against the disposable Compose database."""

from copy import deepcopy
import json
import os
from pathlib import Path
from shutil import copytree
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
from uuid import uuid4

from backend.tests.check_demo_migration import provision, query, require_test_project


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, document):
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")


def run():
    require_test_project()
    password = os.environ["DEMO_TEST_PASSWORD"]
    slug = "catalog-test-" + uuid4().hex
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "content"
        copytree(Path("content"), root)
        path = root / "manifest.json"
        # This deliberately synthetic release is independent of the production bank.
        manifest = read(root / "manifest-sample-v4.json")
        registry_path = root / manifest["concepts"]
        registry = read(registry_path)
        # The shipped M2 demo is present on every installation.
        registry["concepts"].append({"id": slug, "title": "발행 연습", "description": "임시 연습용 개념"})
        project = {
            "slug": slug, "version": 1, "title": "발행 시험", "isSample": True,
            "steps": [{"id": "s", "title": "계산하기", "code": "print(1 + 1)", "conceptId": slug,
                       "concept": "두 수를 더합니다.", "hint": "1에 1을 더하세요.",
                       "quiz": {"id": "q", "kind": "blank", "prompt": "출력되는 수는?", "answer": "2"}}],
        }
        manifest["practiceProjects"].append("practice-test.json")
        candidate = {"projectSlug": slug, "projectVersion": 1}
        manifest["candidates"]["basic"].append(candidate)
        write(registry_path, registry)
        write(root / "practice-test.json", project)
        write(path, manifest)
        try:
            provision(password, path)
            active = f"SELECT version FROM recommendation_candidates WHERE project_slug='{slug}'"
            versions = f"SELECT version FROM step_concepts WHERE project_slug='{slug}' ORDER BY version"
            title = f"SELECT title FROM concepts WHERE concept_id='{slug}'"
            assert query(active) == query(versions) == ["1"]
            assert query(title) == ["발행 연습"]

            project["version"] = candidate["projectVersion"] = 2
            project["steps"][0]["hint"] = "두 번째 버전의 힌트"
            write(root / "practice-test.json", project)
            write(path, manifest)
            conflicting = deepcopy(registry)
            conflicting["concepts"][-1]["title"] = "취소될 변경"
            demo = next(m for m in conflicting["legacyMappings"]
                        if (m["projectSlug"], m["projectVersion"]) == ("lunch-total", 1))
            demo["steps"][0]["conceptId"] = slug
            write(registry_path, conflicting)
            try:
                provision(password, path)
            except CalledProcessError:
                pass
            else:
                raise AssertionError("Publisher accepted a changed concept on an immutable demo step")
            assert query(active) == query(versions) == ["1"]
            assert query(f"SELECT version FROM course_projects WHERE slug='{slug}'") == ["1"]
            assert query(title) == ["발행 연습"]

            write(registry_path, registry)
            provision(password, path)
            assert query(versions) == ["1", "2"] and query(active) == ["2"]

            manifest["practiceProjects"] = []
            manifest["candidates"] = {level: [] for level in manifest["candidates"]}
            write(path, manifest)
            provision(password, path)
            assert query("SELECT COUNT(*) FROM recommendation_candidates") == ["0"]
            assert query(versions) == ["1", "2"]
        finally:
            provision(password)
        assert query(active) == [] and query(versions) == ["1", "2"]
    print("Atomic candidate publication, immutable historical concepts and catalog rollback passed.")


if __name__ == "__main__":
    run()
