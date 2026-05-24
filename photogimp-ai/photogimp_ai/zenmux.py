import base64
import binascii
import json
import math
import urllib.error
import urllib.request

_MAX_ERROR_MESSAGE_LENGTH = 120


class ZenMuxError(RuntimeError):
    def __init__(self, message, status=None, request_id=None):
        super().__init__(message)
        self.status = status
        self.request_id = request_id


def split_vertex_model(model):
    if "/" not in model:
        raise ZenMuxError("ZenMux model must use provider/model format")
    provider, model_name = model.split("/", 1)
    if not provider or not model_name:
        raise ZenMuxError("ZenMux model must use provider/model format")
    return provider, model_name


def build_vertex_predict_url(vertex_base_url, model):
    provider, model_name = split_vertex_model(model)
    return f"{vertex_base_url.rstrip('/')}/v1/publishers/{provider}/models/{model_name}:predict"


def build_vertex_generate_content_url(vertex_base_url, model):
    provider, model_name = split_vertex_model(model)
    return f"{vertex_base_url.rstrip('/')}/v1/publishers/{provider}/models/{model_name}:generateContent"


def _safe_message(message):
    text = str(message or "")
    if len(text) > _MAX_ERROR_MESSAGE_LENGTH:
        return f"{text[:_MAX_ERROR_MESSAGE_LENGTH]}..."
    return text


def _aspect_ratio_from_size(image_size):
    if not image_size or "x" not in image_size:
        return "1:1"
    try:
        width, height = (int(part) for part in image_size.lower().split("x", 1))
    except ValueError:
        return "1:1"
    if width <= 0 or height <= 0:
        return "1:1"
    divisor = math.gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def _decode_image(mime_type, encoded, revised_prompt=None):
    try:
        decoded = base64.b64decode(encoded, validate=True)
    except (binascii.Error, TypeError) as exc:
        raise ZenMuxError("ZenMux response contained invalid image data") from exc
    return {"mime_type": mime_type or "image/png", "bytes": decoded, "revised_prompt": revised_prompt}


def _append_inline_images(images, candidates):
    if not isinstance(candidates, list):
        raise ZenMuxError("ZenMux response had an unexpected image data shape")
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ZenMuxError("ZenMux response had an unexpected image data shape")
        content = candidate.get("content", {})
        if not isinstance(content, dict):
            raise ZenMuxError("ZenMux response had an unexpected image data shape")
        parts = content.get("parts", [])
        if not isinstance(parts, list):
            raise ZenMuxError("ZenMux response had an unexpected image data shape")
        for part in parts:
            if not isinstance(part, dict):
                raise ZenMuxError("ZenMux response had an unexpected image data shape")
            inline = part.get("inlineData") or part.get("inline_data")
            if inline is not None and not isinstance(inline, dict):
                raise ZenMuxError("ZenMux response had an unexpected image data shape")
            if inline and inline.get("data"):
                images.append(_decode_image(inline.get("mimeType") or inline.get("mime_type"), inline["data"]))


def parse_image_response(payload, fetch_url=None):
    if not isinstance(payload, dict):
        raise ZenMuxError("ZenMux response had an unexpected image data shape")

    images = []
    predictions = payload.get("predictions", [])
    if not isinstance(predictions, list):
        raise ZenMuxError("ZenMux response had an unexpected image data shape")
    for item in predictions:
        if not isinstance(item, dict):
            raise ZenMuxError("ZenMux response had an unexpected image data shape")
        encoded = item.get("bytesBase64Encoded")
        if encoded:
            images.append(_decode_image(item.get("mimeType"), encoded))
        remote_url = item.get("gcsUri")
        if remote_url and fetch_url:
            mime_type, image_bytes = fetch_url(remote_url)
            images.append(
                {
                    "mime_type": mime_type or item.get("mimeType") or "image/png",
                    "bytes": image_bytes,
                    "revised_prompt": item.get("prompt"),
                }
            )
        _append_inline_images(images, item.get("candidates", []))

    data = payload.get("data", [])
    if not isinstance(data, list):
        raise ZenMuxError("ZenMux response had an unexpected image data shape")
    for item in data:
        if not isinstance(item, dict):
            raise ZenMuxError("ZenMux response had an unexpected image data shape")
        encoded = item.get("b64_json")
        if encoded:
            images.append(_decode_image("image/png", encoded, item.get("revised_prompt")))

    _append_inline_images(images, payload.get("candidates", []))

    if not images:
        raise ZenMuxError("ZenMux response did not contain image data")
    return images


def _error_message_from_body(body, fallback):
    text = body.strip()
    if text:
        try:
            data = json.loads(text)
        except ValueError:
            pass
        else:
            if isinstance(data, dict):
                error = data.get("error")
                if isinstance(error, dict) and error.get("message"):
                    return _safe_message(error["message"])
                if data.get("message"):
                    return _safe_message(data["message"])
        return _safe_message(text)
    return _safe_message(fallback)


class UrllibTransport:
    def post_json(self, url, headers, payload):
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={**headers, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            request_id = exc.headers.get("x-request-id") if exc.headers else None
            detail = exc.read().decode("utf-8", errors="replace")
            message = _error_message_from_body(detail, exc.reason)
            raise ZenMuxError(message, status=exc.code, request_id=request_id) from exc
        except urllib.error.URLError as exc:
            raise ZenMuxError(_safe_message(exc.reason)) from exc

    def get_bytes(self, url):
        request = urllib.request.Request(url, method="GET")
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return response.headers.get("Content-Type"), response.read()
        except urllib.error.HTTPError as exc:
            message = _error_message_from_body(exc.read().decode("utf-8", errors="replace"), exc.reason)
            raise ZenMuxError(message, status=exc.code) from exc
        except urllib.error.URLError as exc:
            raise ZenMuxError(_safe_message(exc.reason)) from exc


class ZenMuxClient:
    def __init__(self, api_key, vertex_base_url, openai_base_url=None, transport=None):
        self.api_key = api_key
        self.vertex_base_url = vertex_base_url
        self.openai_base_url = openai_base_url or "https://zenmux.ai/api/v1"
        self.transport = transport or UrllibTransport()

    def _headers(self):
        return {"Authorization": f"Bearer {self.api_key}"}

    def _fetch_url(self):
        return getattr(self.transport, "get_bytes", None)

    def generate_image(self, model, prompt, image_size="1024x1024", quality="auto", sample_count=1):
        if model.startswith("google/gemini-"):
            return self.generate_content_image(model, prompt)
        url = build_vertex_predict_url(self.vertex_base_url, model)
        payload = {
            "instances": [{"prompt": prompt}],
            "parameters": {"sampleCount": sample_count},
        }
        if image_size:
            payload["parameters"]["imageSize"] = image_size
        if quality:
            payload["parameters"]["quality"] = quality
        return self._post_with_optional_retry(url, payload)

    def edit_image(self, model, prompt, image_bytes, mime_type="image/png", mask_bytes=None, image_size=None):
        if model.startswith("google/gemini-"):
            return self.edit_gemini_image(model, prompt, image_bytes, mime_type, mask_bytes, image_size)
        url = build_vertex_predict_url(self.vertex_base_url, model)
        image_ref = {
            "bytesBase64Encoded": base64.b64encode(image_bytes).decode("ascii"),
            "mimeType": mime_type,
        }
        instance = {
            "prompt": prompt,
            "image": image_ref,
            "referenceImages": [
                {
                    "referenceId": 1,
                    "referenceImage": image_ref,
                }
            ],
        }
        if mask_bytes is not None:
            mask_ref = {
                "bytesBase64Encoded": base64.b64encode(mask_bytes).decode("ascii"),
                "mimeType": "image/png",
            }
            instance["mask"] = mask_ref
            instance["referenceImages"].append(
                {
                    "referenceId": 2,
                    "referenceImage": mask_ref,
                    "config": {"maskMode": "MASK_MODE_USER_PROVIDED"},
                }
            )
        payload = {"instances": [instance], "parameters": {"sampleCount": 1}}
        if image_size:
            payload["parameters"]["imageSize"] = image_size
        return self._post_with_optional_retry(url, payload)

    def edit_gemini_image(self, model, prompt, image_bytes, mime_type="image/png", mask_bytes=None, image_size=None):
        url = build_vertex_generate_content_url(self.vertex_base_url, model)
        parts = [
            {"text": prompt},
            {
                "inlineData": {
                    "mimeType": mime_type,
                    "data": base64.b64encode(image_bytes).decode("ascii"),
                }
            },
        ]
        if mask_bytes is not None:
            parts[0]["text"] = (
                f"{prompt}\n\nThe first image is the source image. "
                "The second image is a black and white mask. "
                "Edit only the white area in the mask and preserve all black areas."
            )
            parts.append(
                {
                    "inlineData": {
                        "mimeType": "image/png",
                        "data": base64.b64encode(mask_bytes).decode("ascii"),
                    }
                }
            )
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": parts,
                }
            ],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
                "imageConfig": {
                    "aspectRatio": _aspect_ratio_from_size(image_size),
                    "imageSize": "1K",
                },
            },
        }
        response = self.transport.post_json(url, self._headers(), payload)
        return parse_image_response(response, self._fetch_url())

    def generate_content_image(self, model, prompt):
        url = build_vertex_generate_content_url(self.vertex_base_url, model)
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
                "imageConfig": {
                    "aspectRatio": "1:1",
                    "imageSize": "1K",
                },
            },
        }
        response = self.transport.post_json(url, self._headers(), payload)
        return parse_image_response(response, self._fetch_url())

    def _post_with_optional_retry(self, url, payload):
        try:
            response = self.transport.post_json(url, self._headers(), payload)
            return parse_image_response(response, self._fetch_url())
        except ZenMuxError as exc:
            if exc.status != 400:
                raise
            stripped = json.loads(json.dumps(payload))
            params = stripped.get("parameters", {})
            removed = False
            for key in ("quality", "imageSize"):
                if key in params:
                    params.pop(key)
                    removed = True
            if not removed:
                raise
            response = self.transport.post_json(url, self._headers(), stripped)
            return parse_image_response(response, self._fetch_url())
