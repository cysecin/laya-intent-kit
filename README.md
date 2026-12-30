# CysecIn Laya Intent Kit (Apache 2.0)

Lightweight CPU/ONNX serving harness, dynamic INT8 quantizer, and Cloudflare Turnstile gateway for turning plain-English visitor needs into multi-label UI checkboxes using Apache 2.0 `convaiinnovations/laya`.

- **Zero storage / zero logging:** Visitor input is never stored (`Cache-Control: no-store`, `observability: false`).
- **Bring your own checkpoint:** Supply your own fine-tuned `model.onnx`, `tokenizer.json`, and `topics.json`. CysecIn's proprietary production corpus, evaluation gold set, and trained weights are intentionally excluded.
