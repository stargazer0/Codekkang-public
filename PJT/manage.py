"""
CcleCcle 관리 명령어

사용법:
  python manage.py make-admin <아이디>     # 관리자로 지정
  python manage.py remove-admin <아이디>   # 관리자 해제
  python manage.py list-users              # 사용자 목록
"""
import sys

from app import database as db


def main(argv):
    db.init_db()
    if len(argv) >= 2 and argv[0] in ("make-admin", "remove-admin"):
        ok = db.set_admin_by_username(argv[1], argv[0] == "make-admin")
        if not ok:
            print(f"'{argv[1]}' 아이디를 찾을 수 없어요. list-users 로 아이디를 확인하세요.")
            return 1
        print(f"'{argv[1]}' → {'관리자로 지정' if argv[0] == 'make-admin' else '관리자 해제'} 완료")
        return 0
    if argv and argv[0] == "list-users":
        for u in db.admin_list_users():
            flag = " [관리자]" if u["is_admin"] else ""
            print(f"#{u['id']:<4} 아이디: {u['username']:<20} 닉네임: {u['nickname']}{flag}")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
