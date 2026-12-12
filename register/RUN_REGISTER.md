# Run register

Format: task | model@revision | data | numbers | caveats. Dates are 6 Dec 2026.

## R1. Classification baseline (valid)
IsiZuluNewsClassification | Qwen/Qwen2.5-0.5B-Instruct@7ae557604adf67be50417f59c2c2f167def9a775 | 752 headlines | accuracy 0.3883.
Baseline, not a trained model. Logistic-regression probe on mean-pooled embeddings, fit and scored on the task's only split (resubstitution, not held-out). Manual replica of the harness encoder because the harness's MTEB call fails on current mteb. CPU, about 30 min.

## R2. isiXhosa ASR reproduction (valid, does not reproduce the author's claim)
asr-eval | Ntlakanipho/whisper-small-isixhosa@a3c03c4c555664a99f3f8a09499b09c85c67ce15 | google/fleurs@70bb2e84b976b7e960aa89f1c648e09c59f894dd xh_za test, full, n=1041 | WER 37.91, CER 7.89.
fp16 greedy, batch 16, lowercase and punctuation stripped, no other normalisation. The model card claims WER 32.14 / CER 6.99 (marked unverified there). Training-data overlap with FLEURS cannot be ruled out from the card. Model and dataset are CC-BY-4.0, attribution required. Free Kaggle T4.

## R3. QLoRA runs on Qwen2.5-1.5B (R3a and R3b INVALID, R3c valid smoke baseline)
R3a, R3b: loss numbers (15.1 to 8.3 and 15.8 to 8.9) came from the Hugging Face Trainer path under transformers 5.20.2 and are about twice the true per-token loss. INVALID, do not cite. The base model itself is sound (English sanity loss 2.48 fp16, 2.98 in 4-bit, unchanged after the LoRA wrap). Root cause not isolated.
R3c: Qwen/Qwen2.5-1.5B, 4-bit nf4, LoRA r16 (q,k,v,o), 200 steps, batch 16, lr 1e-4, fp16 autocast, manual loss loop. Data: NCHLT isiZulu prompts deduplicated to 1,362 unique texts by the counting used at the time (that count is withdrawn and being recomputed, see DATA_REGISTER) + 751 isiZulu news titles; train 2,008, held out 105 (deduped on text; speaker overlap not controlled). Per-token loss on the held-out set: 7.434 (ppl 1,693) before, 4.893 (ppl 133) after. English sanity 3.022 before, 3.175 after (slight forgetting).
This is a pipeline baseline on a tiny pool, not a model release. News titles are of unclear licence and were dropped from later runs.
Environment: transformers 5.20.2, bitsandbytes 0.50.2, peft 0.21.2, torch 2.11.0+cu130, Kaggle free T4.
