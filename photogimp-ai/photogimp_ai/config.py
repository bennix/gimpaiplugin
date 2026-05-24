import json
from pathlib import Path

OPENAI_BASE_URL = "https://zenmux.ai/api/v1"
VERTEX_BASE_URL = "https://zenmux.ai/api/vertex-ai"
LOCAL_SECRET_KEY = "plaintext_api_key"

SUPPORTED_MODELS = (
    "openai/gpt-image-2",
    "qwen/qwen-image-2.0-pro",
    "google/gemini-3-pro-image-preview",
)

DEFAULT_INPAINT_PROMPT_TEMPLATE = (
    "Inpaint only the masked selection in the provided image. "
    "Use the unmasked pixels as strict visual context. "
    "Preserve the original subject, face, pose, background, camera angle, lighting, and style. "
    "Do not create a new photo, poster, frame, or unrelated object. "
    "Blend the edit seamlessly with the surrounding pixels. "
    "Requested edit: {prompt}"
)

DEFAULT_QWEN_SELECTION_PROMPT_TEMPLATE = "在红色方框内编辑，最终去除红色方框。{prompt}"

DEFAULT_CONFIG = {
    "openai_base_url": OPENAI_BASE_URL,
    "vertex_base_url": VERTEX_BASE_URL,
    "default_model": "openai/gpt-image-2",
    "image_size": "1024x1024",
    "quality": "auto",
    "sample_count": 1,
    "inpaint_prompt_template": DEFAULT_INPAINT_PROMPT_TEMPLATE,
    "qwen_selection_prompt_template": DEFAULT_QWEN_SELECTION_PROMPT_TEMPLATE,
    "allow_plaintext_key_fallback": False,
}

_ALLOWED_KEYS = set(DEFAULT_CONFIG) | {LOCAL_SECRET_KEY}


def load_config(path):
    path = Path(path)
    if not path.exists():
        return dict(DEFAULT_CONFIG)

    data = json.loads(path.read_text(encoding="utf-8"))
    cfg = dict(DEFAULT_CONFIG)
    for key, value in data.items():
        if key in _ALLOWED_KEYS:
            cfg[key] = value
    return cfg


def save_config(path, config):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {key: value for key, value in config.items() if key in _ALLOWED_KEYS}
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def with_plaintext_key(config, api_key):
    cfg = dict(config)
    cfg[LOCAL_SECRET_KEY] = api_key
    cfg["allow_plaintext_key_fallback"] = True
    return cfg
