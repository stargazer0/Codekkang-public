#!/bin/sh
# 대기 프로그램 내리기. 올라와 있던 llama-server 도 대기 프로그램이 같이 내린다 (SIGTERM 처리).
cd "$(dirname "$0")" || exit 1
if ! [ -f logs/ai_server.pid ] || ! kill -0 "$(cat logs/ai_server.pid)" 2>/dev/null; then
    echo "실행 중 아님"
    exit 0
fi
pid=$(cat logs/ai_server.pid)
kill "$pid"
for _ in $(seq 30); do
    kill -0 "$pid" 2>/dev/null || { echo "종료 pid $pid"; rm -f logs/ai_server.pid; exit 0; }
    sleep 1
done
echo "30초 안에 안 꺼짐 (pid $pid). 확인 필요"
exit 1
