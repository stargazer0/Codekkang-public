# Qwen3-Coder-30B-A3B 를 27B 교사 채점 데이터(out/train.jsonl)로 QLoRA 학습하고, 16비트로 합쳐 merged/ 에 저장한다 (RunPod)
# 손실은 assistant(채점 JSON) 부분에서만 계산한다. 채팅 템플릿은 모델 것 그대로 (llama-server --jinja 와 같게)
# 중간 저장(ckpt/)이 있으면 이어서 학습한다.
# 사용: python3 train.py
import glob, json, os
from unsloth import FastLanguageModel
from unsloth.chat_templates import train_on_responses_only
from datasets import load_dataset
from trl import SFTConfig, SFTTrainer

BASE = os.environ.get("BASE", "unsloth/Qwen3-Coder-30B-A3B-Instruct")
MAXLEN = int(os.environ.get("MAXLEN", "6144"))
EPOCHS = float(os.environ.get("EPOCHS", "2"))
HERE = os.path.dirname(os.path.abspath(__file__))

model, tok = FastLanguageModel.from_pretrained(BASE, max_seq_length=MAXLEN, load_in_4bit=True, dtype=None)
model = FastLanguageModel.get_peft_model(
    model, r=16, lora_alpha=32, lora_dropout=0, bias="none",
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth", random_state=7)

ds = load_dataset("json", data_files=os.path.join(HERE, "out", "train.jsonl"))["train"]
ds = ds.map(lambda b: {"text": [tok.apply_chat_template(m, tokenize=False) for m in b["messages"]]},
            batched=True, remove_columns=ds.column_names)
before = len(ds)
ds = ds.filter(lambda b: [len(tok(t).input_ids) <= MAXLEN for t in b["text"]], batched=True)
print("학습 데이터 %d건 (길이 초과로 뺀 것 %d건)" % (len(ds), before - len(ds)), flush=True)

trainer = SFTTrainer(
    model=model, tokenizer=tok, train_dataset=ds,
    args=SFTConfig(dataset_text_field="text", max_seq_length=MAXLEN, per_device_train_batch_size=2,
                   gradient_accumulation_steps=8, num_train_epochs=EPOCHS, learning_rate=1e-4, warmup_ratio=0.05,
                   lr_scheduler_type="cosine", logging_steps=5, optim="adamw_8bit", bf16=True, seed=7,
                   output_dir=os.path.join(HERE, "ckpt"), save_strategy="steps", save_steps=40, save_total_limit=2,
                   report_to="none"))
trainer = train_on_responses_only(trainer, instruction_part="<|im_start|>user\n", response_part="<|im_start|>assistant\n")
resume = bool(glob.glob(os.path.join(HERE, "ckpt", "checkpoint-*")))
stats = trainer.train(resume_from_checkpoint=resume or None)
json.dump(trainer.state.log_history, open(os.path.join(HERE, "out", "train_log.json"), "w"), indent=1)
print(stats, flush=True)

model.save_pretrained(os.path.join(HERE, "lora"))
tok.save_pretrained(os.path.join(HERE, "lora"))
model.save_pretrained_merged(os.path.join(HERE, "merged"), tok, save_method="merged_16bit")
print("합친 모델 저장 끝", flush=True)
