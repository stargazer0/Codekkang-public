"""
SQLite(app/pystep.db)에 쌓인 데이터를 MariaDB로 옮긴다. (사용자 · 학습 기록 · 오답 노트 · 단어장 등 전부)

사용법 (프로젝트 폴더에서):
    python scripts/migrate_sqlite_to_mariadb.py --to mysql://kkang:비밀번호@127.0.0.1:3306/codekkang
    python scripts/migrate_sqlite_to_mariadb.py --to mysql://... --sqlite app/pystep.db --wipe

- MariaDB 쪽 테이블은 자동으로 만든다 (app/storage/schema_mariadb.sql).
- 대상 테이블에 이미 데이터가 있으면 멈춘다. 지우고 다시 옮기려면 --wipe.
- 원본 SQLite 파일은 읽기만 하고 바꾸지 않는다.
- 옮긴 뒤 .env 의 DB_URL 을 MariaDB 주소로 바꾸고 서버를 다시 켜면 된다.
"""
import argparse
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# 부모 테이블(users)부터 옮긴다
TABLES = ["users", "sessions", "wrong_notes", "submissions", "problem_clears", "game_clears", "hint_unlocks",
          "exp_log", "vocab_progress", "daily_answers", "custom_words", "project_steps", "speech_log"]
BATCH = 500


def main() -> int:
    ap = argparse.ArgumentParser(description="SQLite → MariaDB 데이터 이전")
    ap.add_argument("--to", required=True, help="mysql://user:password@host:3306/dbname")
    ap.add_argument("--sqlite", default=os.path.join("app", "pystep.db"), help="원본 SQLite 파일 (기본: app/pystep.db)")
    ap.add_argument("--wipe", action="store_true", help="대상 테이블의 기존 데이터를 지우고 옮기기")
    args = ap.parse_args()

    src_path = args.sqlite if os.path.isabs(args.sqlite) else os.path.join(ROOT, args.sqlite)
    if not os.path.exists(src_path):
        print(f"원본 SQLite 파일이 없어요: {src_path}")
        return 1

    # 원본 SQLite를 최신 구조로 맞춘 뒤(새 칼럼 추가) 읽는다 → 읽기 전용 사본으로 작업해서 원본은 그대로 둔다
    import shutil
    import tempfile
    tmp = os.path.join(tempfile.mkdtemp(prefix="kkang_migrate_"), "src.db")
    shutil.copy2(src_path, tmp)
    os.environ["DB_URL"] = "sqlite:///" + tmp
    from app import config
    config.reload()
    from app import database as db
    from app import storage
    db.init_db()

    src = sqlite3.connect(tmp)
    src.row_factory = sqlite3.Row

    os.environ["DB_URL"] = args.to
    config.reload()
    if not storage.is_mysql():
        print("--to 는 mysql:// 로 시작해야 해요.")
        return 1
    print(f"대상: {config.DB.safe_url()}")
    db.init_db()

    dst = storage.connect()
    try:
        cur = dst.cursor()
        counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
        # init_db가 빈 DB에 만드는 행은 없으므로, 0이 아니면 이미 옮긴 데이터가 있는 것
        if any(counts.values()):
            if not args.wipe:
                print("대상 DB에 이미 데이터가 있어요:", {t: n for t, n in counts.items() if n})
                print("지우고 다시 옮기려면 --wipe 를 붙이세요.")
                return 1
            for t in reversed(TABLES):
                cur.execute(f"DELETE FROM {t}")
            dst.commit()

        total = {}
        for t in TABLES:
            src_cols = [r[1] for r in src.execute(f"PRAGMA table_info({t})").fetchall()]
            dst_cols = storage.table_columns(cur, t)
            cols = [c for c in dst_cols if c in src_cols]
            dropped = [c for c in src_cols if c not in dst_cols]
            col_sql = ", ".join(f"`{c}`" for c in cols)
            sql = f"INSERT INTO {t} ({col_sql}) VALUES ({', '.join('?' for _ in cols)})"
            rows = src.execute(f"SELECT {', '.join(cols)} FROM {t}").fetchall()
            for i in range(0, len(rows), BATCH):
                cur.executemany(sql, [tuple(r) for r in rows[i:i + BATCH]])
            dst.commit()
            total[t] = len(rows)
            note = f"  (옮기지 않은 예전 칼럼: {', '.join(dropped)})" if dropped else ""
            print(f"  {t:<15} {len(rows):>6}행{note}")

        # 검증: 행 수 비교
        bad = {t: (n, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t, n in total.items()}
        bad = {t: v for t, v in bad.items() if v[0] != v[1]}
        if bad:
            print("행 수가 다른 테이블:", bad)
            return 1
        print(f"\n완료! 총 {sum(total.values())}행을 옮겼어요.")
        print("이제 .env 의 DB_URL 을 위 MariaDB 주소로 바꾸고 서버를 다시 켜세요.")
        return 0
    finally:
        dst.close()
        src.close()


if __name__ == "__main__":
    sys.exit(main())
