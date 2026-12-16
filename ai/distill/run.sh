#!/bin/bash
# RunPod 에서 전 과정을 차례로 돌린다. 단계마다 .done_<단계> 를 남겨, 끊겨서 다시 돌리면 끝난 단계는 건너뛴다.
#   setup      llama.cpp 빌드(CUDA), 학습 도구 설치, 교사·학생 GGUF 받기 (학생 원본 61GB 는 뒤에서 따로 받는다)
#   data       교사(27B) llama-server 를 띄우고 datagen.py all
#   eval_base  학습 전 Coder(Q4_K_M) 로 평가용 200건 채점
#   train      QLoRA 학습 + 16비트로 합치기
#   gguf       합친 모델을 GGUF Q4_K_M 으로
#   eval_tuned 학습 후 Coder 로 평가용 200건 채점
# 사용: nohup bash run.sh > run.log 2>&1 &
set -u
W=/workspace; D=$W/distill; M=$W/models; L=$W/llama.cpp
export HF_HOME=$W/hf HF_HUB_ENABLE_HF_TRANSFER=1 PYTHONUNBUFFERED=1
export PATH=/usr/local/cuda/bin:$PATH     # runpod/pytorch 이미지는 CUDA 도구가 있지만 PATH 에 없다
export PIP_BREAK_SYSTEM_PACKAGES=1        # 이미지의 torch 가 시스템 파이썬에 있다 (PEP 668). 일회용 Pod 라 그대로 설치
mkdir -p $M $D/out
cd $D

step() { if [ -e $D/.done_$1 ]; then echo "건너뜀 $1"; return 1; fi; echo "== $1 $(date +%T)"; return 0; }
ok() { touch $D/.done_$1; echo "== $1 끝 $(date +%T)"; }
die() { echo "!! $*  $(date +%T)"; exit 1; }

serve() {   # serve 모델파일 슬롯수 컨텍스트
  pkill -f llama-server; sleep 3
  $L/build/bin/llama-server -m "$1" -ngl 99 -np $2 -c $3 --host 127.0.0.1 --port 8080 --jinja \
    > $D/out/server_$(basename "$1" .gguf).log 2>&1 &
  for i in $(seq 300); do
    curl -sf 127.0.0.1:8080/health > /dev/null && { echo "서버 준비 $(basename "$1") np=$2"; return 0; }
    kill -0 $! 2>/dev/null || return 1
    sleep 2
  done
  return 1
}

fetch() {   # fetch 저장소 [파일]   (HF_HOME 캐시 또는 $M 에 받는다)
  python3 - "$@" <<'EOF'
import sys
from huggingface_hub import hf_hub_download, snapshot_download
repo = sys.argv[1]
if len(sys.argv) > 2:
    print(hf_hub_download(repo, sys.argv[2], local_dir="/workspace/models"))
else:
    print(snapshot_download(repo, allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "*.jinja"]))
EOF
}

TEACHER=$M/Qwen3.8-27B-UD-Q4_K_M.gguf
BASEQ=$M/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf
TUNED=$M/coder-tuned-Q4_K_M.gguf

if step setup; then
  apt-get update -qq && apt-get install -y -qq cmake build-essential git curl > /dev/null || die "apt"
  pip install -q --upgrade "huggingface_hub[hf_transfer]" hf_transfer || die "pip hf"
  pip install -q unsloth || die "pip unsloth"
  pip install -q gguf sentencepiece protobuf || die "pip gguf"
  [ -d $L ] || git clone -q --depth 1 https://github.com/ggml-org/llama.cpp $L || die "clone"
  cmake -S $L -B $L/build -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=80 -DLLAMA_CURL=OFF > $D/out/cmake.log 2>&1 || die "cmake"
  cmake --build $L/build -j$(nproc) --target llama-server llama-quantize >> $D/out/cmake.log 2>&1 || die "build"
  fetch unsloth/Qwen3.8-27B-GGUF Qwen3.8-27B-UD-Q4_K_M.gguf || die "teacher"
  fetch unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf || die "coder gguf"
  ok setup
fi

# 학생 원본(약 61GB)은 데이터를 만드는 동안 뒤에서 받는다
[ -e $D/.done_base_hf ] || ( fetch unsloth/Qwen3-Coder-30B-A3B-Instruct > $D/out/base_hf.log 2>&1 && touch $D/.done_base_hf ) &
BG=$!

if step data; then
  serve $TEACHER 16 131072 || serve $TEACHER 8 65536 || die "교사 서버"
  WORKERS=16 python3 datagen.py gen rubric answers grade build || die "datagen"
  [ -s out/train.jsonl ] && [ -s out/eval.jsonl ] || die "학습 데이터 없음"
  ok data
fi

# 2000건(문제 200 × 답안 10)이 안 되면 모자란 수준의 문제를 더 출제해 채운다. 3번 해도 모자라면 학습 전에 멈춘다
count() { cat out/train.jsonl out/eval.jsonl | wc -l; }
if step fill; then
  for r in 1 2 3; do
    [ "$(count)" -eq 2000 ] && break
    # 수준별 새 출제 목표 = 지금 통과한 문제 수 + 모자란 문제 수 × 1.6 (빈칸 문제는 10건을 못 채우는 것이 있어 넉넉히)
    read NB NM <<< "$(python3 - <<'EOF'
import collections, json, math
full = collections.Counter()
for f in ("out/train.jsonl", "out/eval.jsonl"):
    for l in open(f, encoding="utf-8"):
        full[json.loads(l)["meta"]["level"]] += 1
gen = collections.Counter(g["level"] for g in map(json.loads, open("out/gen.jsonl", encoding="utf-8")) if g.get("ok"))
print(*[gen[lv] + math.ceil((100 - full[lv] // 10) * 1.6) for lv in ("입문", "중급")])
EOF
)"
    echo "데이터 $(count)건 → 문제 더 출제 ($r회, 목표 입문 $NB · 중급 $NM)"
    serve $TEACHER 16 131072 || serve $TEACHER 8 65536 || die "교사 서버"
    GEN_NEED_BASIC=$NB GEN_NEED_MID=$NM GEN_TRIES=$((300 + 300 * r)) WORKERS=16 \
      python3 datagen.py gen rubric answers grade more build || die "datagen 보충"
  done
  [ "$(count)" -eq 2000 ] || die "데이터 $(count)건, 2000건을 못 채움"
  ok fill
fi

if step eval_base; then
  serve $BASEQ 8 65536 || die "기본 Coder 서버"
  WORKERS=8 python3 evaluate.py coder-base || die "eval base"
  ok eval_base
fi

pkill -f llama-server
if step train; then
  wait $BG 2>/dev/null
  [ -e $D/.done_base_hf ] || fetch unsloth/Qwen3-Coder-30B-A3B-Instruct || die "base hf"
  python3 train.py || die "train"
  ok train
fi

if step gguf; then
  python3 $L/convert_hf_to_gguf.py $D/merged --outtype bf16 --outfile $M/coder-tuned-bf16.gguf || die "convert"
  $L/build/bin/llama-quantize $M/coder-tuned-bf16.gguf $TUNED Q4_K_M || die "quantize"
  rm -f $M/coder-tuned-bf16.gguf
  ok gguf
fi

if step eval_tuned; then
  serve $TUNED 8 65536 || die "학습 Coder 서버"
  WORKERS=8 python3 evaluate.py coder-tuned || die "eval tuned"
  ok eval_tuned
fi
pkill -f llama-server
echo "== 모두 끝 $(date +%T)"
