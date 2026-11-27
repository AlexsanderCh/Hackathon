from app import models

# Порядок и состав OpenAI (утверждённый список).
openai_ids = [m["id"] for m in models.models_for("openai")]
expected_openai = [
    "gpt-6.2-sol", "gpt-6.2-astra", "gpt-6.1-terra", "gpt-6.1-sol",
    "gpt-6-astra", "gpt-6-sol", "gpt-6-luna",
    "gpt-5.6-sol", "gpt-5.6-terra", "gpt-5.6-luna",
]
assert openai_ids == expected_openai, f"OpenAI порядок неверен: {openai_ids}"
print("OpenAI: OK (10 моделей, верный порядок)")

# DeepSeek — только 2, в порядке flash, v4-pro.
deepseek_ids = [m["id"] for m in models.models_for("deepseek")]
assert deepseek_ids == ["deepseek-flash", "deepseek-v4-pro"], deepseek_ids
print("DeepSeek: OK (2 модели, flash первым)")

# Qwen — 4 актуальных + 4 устаревших.
qwen = models.models_for("qwen")
qwen_current = [m["id"] for m in qwen if m["status"] == "current"]
qwen_legacy = [m["id"] for m in qwen if m["status"] == "legacy"]
assert qwen_current == ["qwen4-max", "qwen3.8-max", "qwen3.8-flash", "qwen3.7-plus"]
assert qwen_legacy == ["qwen-max", "qwen-plus", "qwen-turbo", "qwen-long"]
print("Qwen: OK (4 current + 4 legacy)")

# Устаревших OpenAI/DeepSeek нет в каталоге (GPT-4*, deepseek-chat/reasoner удалены).
all_ids = [m["id"] for m in models.MODELS]
for removed in ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini", "deepseek-chat", "deepseek-reasoner"]:
    assert removed not in all_ids, f"{removed} всё ещё в каталоге"
print("Удалены старые OpenAI/DeepSeek: OK")

# Умолчания.
assert models.DEFAULT_MODEL == {"openai": "gpt-6.2-sol", "deepseek": "deepseek-v4-pro", "qwen": "qwen4-max"}
print("Модели по умолчанию: OK")

# Нет дубликатов.
seen = set()
for m in models.MODELS:
    key = (m["provider"], m["id"])
    assert key not in seen, f"дубликат {key}"
    seen.add(key)
print("Дубликатов нет; всего моделей:", len(models.MODELS))

print("CHECK MODELS OK")
