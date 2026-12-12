#!/bin/sh
# 대기 프로그램 띄우기. 이미 떠 있으면 아무것도 하지 않는다.
# GPU 는 모델을 띄울 때마다 0번을 먼저 보고, 다른 팀이 쓰고 있으면 1번을 쓴다 (2026-12-12 사용자 결정). 순서를 바꾸려면 CODEKKANG_GPU=1,0 ./start.sh
# 사용: ./start.sh            실제 모델
#       ./start.sh --fake     가짜 AI (GPU·모델 없이 AWS 통신 시험)
cd "$(dirname "$0")" || exit 1
mkdir -p logs
if [ -f logs/ai_server.pid ] && kill -0 "$(cat logs/ai_server.pid)" 2>/dev/null; then
    echo "이미 실행 중 (pid $(cat logs/ai_server.pid))"
    exit 0
fi
CODEKKANG_GPU=${CODEKKANG_GPU:-0,1} nohup python3 ai_server.py "$@" >> logs/ai_server.log 2>&1 &
echo $! > logs/ai_server.pid
sleep 2
if kill -0 "$(cat logs/ai_server.pid)" 2>/dev/null; then
    echo "시작 pid $(cat logs/ai_server.pid)"
    curl -s http://127.0.0.1:18080/health; echo
else
    echo "시작 실패. logs/ai_server.log 를 볼 것"
    tail -5 logs/ai_server.log
    exit 1
fi
