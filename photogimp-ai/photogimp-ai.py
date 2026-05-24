#!/usr/bin/env python3
import sys
import traceback
from pathlib import Path

import gi

gi.require_version("Gimp", "3.0")
from gi.repository import Gimp
from gi.repository import GLib

PROC_GENERATE = "python-fu-photogimp-ai-generate"
PROC_INPAINT = "python-fu-photogimp-ai-inpaint-selection"
PROC_SETTINGS = "python-fu-photogimp-ai-settings"
ZENMUX_INVITE_URL = "https://zenmux.ai/invite/GBQMC5"


def debug_log(message):
    log_path = config_path().with_suffix(".log")
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(message + "\n")
    except OSError:
        pass


def _success(procedure):
    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


def _cancel(procedure):
    return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())


def config_path():
    gimp_root = Path.home() / "Library" / "Application Support" / "GIMP"
    candidates = sorted(
        (path for path in gimp_root.glob("3.*") if path.is_dir()),
        key=lambda path: path.name,
        reverse=True,
    )
    config_dir = candidates[0] if candidates else gimp_root / "3.0"
    return (
        config_dir
        / "plug-in-settings"
        / "photogimp-ai.json"
    )


def load_runtime_config():
    from photogimp_ai.config import load_config

    return load_config(config_path())


def resolve_api_key(cfg):
    from photogimp_ai.config import LOCAL_SECRET_KEY
    from photogimp_ai.keyring import MacOSKeychain

    key = MacOSKeychain().read()
    if key:
        return key
    if cfg.get("allow_plaintext_key_fallback"):
        return cfg.get(LOCAL_SECRET_KEY)
    return None


def selection_bounds(image):
    success, exists, x1, y1, x2, y2 = Gimp.Selection.bounds(image)
    if not success or not exists:
        return None
    return x1, y1, x2 - x1, y2 - y1


def prompt_image_size_options(image=None, bounds=None):
    options = []
    if image is not None:
        options.append(f"{image.get_width()}x{image.get_height()}")
    if bounds is not None:
        _, _, width, height = bounds
        selection_size = f"{width}x{height}"
        if selection_size not in options:
            options.append(f"{selection_size} (selection)")
    return options


def inpaint_prompt(user_prompt, template):
    template = (template or "").strip()
    if "{prompt}" in template:
        return template.replace("{prompt}", user_prompt)
    if template:
        return f"{template}\n\nRequested edit: {user_prompt}"
    return user_prompt


def qwen_selection_prompt(user_prompt, template):
    return inpaint_prompt(user_prompt, template)


def uses_visual_selection_box(model):
    return model.startswith("qwen/")


def run_settings(procedure, run_mode, image, drawables, config, data):
    debug_log(f"run_settings start run_mode={run_mode!r}")
    if run_mode != Gimp.RunMode.INTERACTIVE:
        debug_log("run_settings canceled: non-interactive")
        return _cancel(procedure)

    try:
        from photogimp_ai.config import LOCAL_SECRET_KEY, save_config, with_plaintext_key
        from photogimp_ai.dialogs import (
            ask_plaintext_fallback,
            run_settings_dialog,
            show_error,
            show_info,
        )
        from photogimp_ai.keyring import KeychainError, MacOSKeychain

        cfg = load_runtime_config()
        existing_key = resolve_api_key(cfg) or ""
        debug_log(f"run_settings dialog opening has_key={bool(existing_key)}")
        result = run_settings_dialog(cfg, existing_key)
        debug_log(f"run_settings dialog closed accepted={result is not None}")
        if result is None:
            return _cancel(procedure)

        api_key = result.pop("api_key", "")
        cfg.update(result)
        if api_key:
            try:
                MacOSKeychain().save(api_key)
                cfg.pop(LOCAL_SECRET_KEY, None)
                cfg["allow_plaintext_key_fallback"] = False
            except KeychainError as exc:
                if ask_plaintext_fallback(None):
                    cfg = with_plaintext_key(cfg, api_key)
                else:
                    show_error(None, "API key was not saved", str(exc))
                    return _cancel(procedure)

        save_config(config_path(), cfg)
        show_info(None, "PhotoGIMP AI Settings", "ZenMux settings saved.")
        debug_log("run_settings success")
        return _success(procedure)
    except Exception:
        debug_log("run_settings exception:\n" + traceback.format_exc())
        return _cancel(procedure)


def run_generate(procedure, run_mode, image, drawables, config, data):
    if run_mode != Gimp.RunMode.INTERACTIVE:
        return _cancel(procedure)

    from gi.repository import Gio
    from photogimp_ai.dialogs import run_prompt_dialog, show_error, show_missing_api_key
    from photogimp_ai.gimp_io import create_image_from_file, import_file_as_layer, write_temp_image_bytes
    from photogimp_ai.zenmux import ZenMuxClient, ZenMuxError

    cfg = load_runtime_config()
    api_key = resolve_api_key(cfg)
    if not api_key:
        show_missing_api_key(None, ZENMUX_INVITE_URL)
        return _cancel(procedure)

    request = run_prompt_dialog(
        "Generate Image",
        cfg["default_model"],
        image_size_options=prompt_image_size_options(image),
    )
    if not request or not request["prompt"]:
        return _cancel(procedure)

    try:
        client = ZenMuxClient(api_key, cfg["vertex_base_url"], cfg["openai_base_url"])
        results = client.generate_image(
            request["model"],
            request["prompt"],
            image_size=request["image_size"],
            quality=request["quality"],
            sample_count=1,
        )
        for result in results:
            path = write_temp_image_bytes(result["bytes"])
            if image is None:
                create_image_from_file(Gimp, Gio, path)
            else:
                import_file_as_layer(Gimp, Gio, image, path, f"AI - {request['model']}")
        Gimp.displays_flush()
        return _success(procedure)
    except ZenMuxError as exc:
        show_error(None, "ZenMux request failed", str(exc))
        return _cancel(procedure)
    except Exception as exc:
        show_error(None, "PhotoGIMP AI failed", str(exc))
        return _cancel(procedure)


def _run_image_to_image(procedure, image, drawables, title, requires_selection):
    if not drawables:
        return _cancel(procedure)

    from gi.repository import Gio
    from photogimp_ai.dialogs import run_prompt_dialog, show_error, show_missing_api_key
    from photogimp_ai.gimp_io import (
        apply_current_selection_to_layer,
        export_drawables_to_png,
        export_selection_mask_to_png,
        export_visible_image_with_selection_box_to_png,
        export_visible_image_to_png,
        fit_layer_to_image,
        import_file_as_layer,
        write_temp_image_bytes,
    )
    from photogimp_ai.zenmux import ZenMuxClient, ZenMuxError

    cfg = load_runtime_config()
    api_key = resolve_api_key(cfg)
    if not api_key:
        show_missing_api_key(None, ZENMUX_INVITE_URL)
        return _cancel(procedure)

    if requires_selection and Gimp.Selection.is_empty(image):
        show_error(None, "Selection required", "Create a selection before using AI > Inpaint Selection.")
        return _cancel(procedure)

    bounds = selection_bounds(image) if requires_selection else None
    request = run_prompt_dialog(
        title,
        cfg["default_model"],
        prompt_label="Edit prompt",
        image_size_options=prompt_image_size_options(image, bounds),
    )
    if not request or not request["prompt"]:
        return _cancel(procedure)

    try:
        source_path = write_temp_image_bytes(b"", suffix=".png")
        source_path.unlink(missing_ok=True)
        if requires_selection:
            if uses_visual_selection_box(request["model"]):
                export_visible_image_with_selection_box_to_png(Gimp, Gio, image, source_path, bounds)
            else:
                export_visible_image_to_png(Gimp, Gio, image, source_path)
        else:
            export_drawables_to_png(Gimp, Gio, image, [drawables[0]], source_path)
        source_bytes = source_path.read_bytes()

        mask_bytes = None
        if requires_selection and not uses_visual_selection_box(request["model"]):
            mask_path = write_temp_image_bytes(b"", suffix=".png")
            mask_path.unlink(missing_ok=True)
            export_selection_mask_to_png(Gimp, Gio, image, mask_path)
            mask_bytes = mask_path.read_bytes()

        client = ZenMuxClient(api_key, cfg["vertex_base_url"], cfg["openai_base_url"])
        if requires_selection and uses_visual_selection_box(request["model"]):
            request_prompt = qwen_selection_prompt(request["prompt"], cfg.get("qwen_selection_prompt_template"))
        elif requires_selection:
            request_prompt = inpaint_prompt(request["prompt"], cfg.get("inpaint_prompt_template"))
        else:
            request_prompt = request["prompt"]
        request_image_size = (
            f"{image.get_width()}x{image.get_height()}" if requires_selection else request["image_size"]
        )
        results = client.edit_image(
            request["model"],
            request_prompt,
            source_bytes,
            mime_type="image/png",
            mask_bytes=mask_bytes,
            image_size=request_image_size,
        )
        for result in results:
            path = write_temp_image_bytes(result["bytes"])
            layer = import_file_as_layer(Gimp, Gio, image, path, f"AI - {request['model']}")
            if requires_selection:
                fit_layer_to_image(layer, image)
                apply_current_selection_to_layer(Gimp, layer)
        Gimp.displays_flush()
        return _success(procedure)
    except ZenMuxError as exc:
        show_error(None, "ZenMux request failed", str(exc))
        return _cancel(procedure)
    except Exception as exc:
        show_error(None, "PhotoGIMP AI failed", str(exc))
        return _cancel(procedure)


def run_inpaint(procedure, run_mode, image, drawables, config, data):
    if run_mode != Gimp.RunMode.INTERACTIVE:
        return _cancel(procedure)
    return _run_image_to_image(procedure, image, drawables, "Inpaint Selection", True)


class PhotoGimpAI(Gimp.PlugIn):
    def do_query_procedures(self):
        return [PROC_GENERATE, PROC_INPAINT, PROC_SETTINGS]

    def do_create_procedure(self, name):
        procedure = Gimp.ImageProcedure.new(
            self, name, Gimp.PDBProcType.PLUGIN, self._runner(name), None
        )
        procedure.set_image_types("*")
        procedure.set_documentation("PhotoGIMP AI", "ZenMux-powered image generation and editing.", name)
        procedure.set_attribution("PhotoGIMP AI contributors", "PhotoGIMP AI contributors", "2026")

        if name == PROC_GENERATE:
            procedure.set_menu_label("Generate Image...")
            procedure.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.ALWAYS)
        elif name == PROC_INPAINT:
            procedure.set_menu_label("Inpaint Selection...")
            procedure.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE)
        elif name == PROC_SETTINGS:
            procedure.set_menu_label("Settings...")
            procedure.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.ALWAYS)

        procedure.add_menu_path("<Image>/AI")
        return procedure

    def _runner(self, name):
        if name == PROC_GENERATE:
            return run_generate
        if name == PROC_INPAINT:
            return run_inpaint
        return run_settings


Gimp.main(PhotoGimpAI.__gtype__, sys.argv)
