from photogimp_ai.config import SUPPORTED_MODELS
import re

_GIMP_UI_READY = False


def _gtk():
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    return Gtk


def _gimp_ui():
    global _GIMP_UI_READY

    import gi

    gi.require_version("GimpUi", "3.0")
    from gi.repository import GimpUi

    if not _GIMP_UI_READY:
        GimpUi.init("photogimp-ai")
        _GIMP_UI_READY = True
    return GimpUi


def show_error(parent, title, message):
    Gtk = _gtk()
    dialog = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.OK,
        text=title,
    )
    dialog.format_secondary_text(message)
    dialog.run()
    dialog.destroy()


def show_info(parent, title, message):
    Gtk = _gtk()
    dialog = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.INFO,
        buttons=Gtk.ButtonsType.OK,
        text=title,
    )
    dialog.format_secondary_text(message)
    dialog.run()
    dialog.destroy()


def show_missing_api_key(parent, invite_url):
    Gtk = _gtk()
    dialog = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.ERROR,
        buttons=Gtk.ButtonsType.OK,
        text="Missing ZenMux API key",
    )
    dialog.format_secondary_text("Open AI > Settings... and save your ZenMux API key.")
    box = dialog.get_message_area()
    link = Gtk.LinkButton.new_with_label(invite_url, "Create a ZenMux API key")
    link.set_halign(Gtk.Align.START)
    box.pack_start(link, False, False, 0)
    dialog.show_all()
    dialog.run()
    dialog.destroy()


def ask_plaintext_fallback(parent):
    Gtk = _gtk()
    dialog = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.WARNING,
        buttons=Gtk.ButtonsType.NONE,
        text="Keychain save failed",
    )
    dialog.format_secondary_text(
        "Save the ZenMux API key in the local PhotoGIMP AI config file as plaintext?"
    )
    dialog.add_button("_Cancel", Gtk.ResponseType.CANCEL)
    dialog.add_button("_Save Plaintext", Gtk.ResponseType.OK)
    response = dialog.run()
    dialog.destroy()
    return response == Gtk.ResponseType.OK


def choose_model(combo, default_model):
    active_index = 0
    for index, model in enumerate(SUPPORTED_MODELS):
        combo.append_text(model)
        if model == default_model:
            active_index = index
    combo.set_active(active_index)


def _add_label(box, text):
    Gtk = _gtk()
    label = Gtk.Label(label=text)
    label.set_xalign(0)
    box.pack_start(label, False, False, 0)
    return label


def _new_dialog(title):
    Gtk = _gtk()
    GimpUi = _gimp_ui()
    use_header_bar = Gtk.Settings.get_default().get_property("gtk-dialogs-use-header")
    dialog = GimpUi.Dialog(use_header_bar=use_header_bar, title=title, role="photogimp-ai")
    dialog.set_default_size(520, -1)
    dialog.set_position(Gtk.WindowPosition.CENTER)
    return dialog


def _run_dialog(dialog):
    Gtk = _gtk()
    dialog.show_all()
    dialog.present()
    while Gtk.events_pending():
        Gtk.main_iteration()
    return dialog.run()


def _text_view_value(text_view):
    buffer = text_view.get_buffer()
    start = buffer.get_start_iter()
    end = buffer.get_end_iter()
    return buffer.get_text(start, end, True).strip()


def _set_text_view_value(text_view, value):
    text_view.get_buffer().set_text(value or "")


def _active_combo_text(combo):
    child = combo.get_child() if hasattr(combo, "get_child") else None
    if child is not None and hasattr(child, "get_text"):
        return child.get_text().strip()
    active = combo.get_active_text()
    return active.strip() if active else ""


def _image_size_value(combo):
    value = _active_combo_text(combo)
    match = re.match(r"^\s*(\d+x\d+)", value)
    return match.group(1) if match else value


def run_prompt_dialog(title, default_model, prompt_label="Prompt", image_size_options=None):
    Gtk = _gtk()
    dialog = _new_dialog(title)
    dialog.add_button("_Cancel", Gtk.ResponseType.CANCEL)
    dialog.add_button("_Run", Gtk.ResponseType.OK)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.set_border_width(12)
    dialog.get_content_area().add(box)

    _add_label(box, prompt_label)
    prompt = Gtk.TextView()
    prompt.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    prompt.set_accepts_tab(False)
    prompt.set_left_margin(6)
    prompt.set_right_margin(6)
    prompt.set_top_margin(6)
    prompt.set_bottom_margin(6)

    prompt_scroll = Gtk.ScrolledWindow()
    prompt_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    prompt_scroll.set_min_content_height(160)
    prompt_scroll.set_shadow_type(Gtk.ShadowType.IN)
    prompt_scroll.add(prompt)
    box.pack_start(prompt_scroll, True, True, 0)

    _add_label(box, "Model")
    model = Gtk.ComboBoxText()
    choose_model(model, default_model)
    box.pack_start(model, False, False, 0)

    _add_label(box, "Image size")
    image_size = Gtk.ComboBoxText.new_with_entry()
    options = image_size_options or []
    seen_sizes = set()
    for value in options + ["1024x1024", "1536x1024", "1024x1536", "512x512", "768x768"]:
        if value and value not in seen_sizes:
            image_size.append_text(value)
            seen_sizes.add(value)
    image_size.set_active(0)
    box.pack_start(image_size, False, False, 0)

    _add_label(box, "Quality")
    quality = Gtk.ComboBoxText()
    for value in ("auto", "low", "medium", "high"):
        quality.append_text(value)
    quality.set_active(0)
    box.pack_start(quality, False, False, 0)

    response = _run_dialog(dialog)
    result = None
    if response == Gtk.ResponseType.OK:
        result = {
            "prompt": _text_view_value(prompt),
            "model": model.get_active_text(),
            "image_size": _image_size_value(image_size),
            "quality": quality.get_active_text(),
        }
    dialog.destroy()
    return result


def run_settings_dialog(config, existing_key=""):
    Gtk = _gtk()
    dialog = _new_dialog("PhotoGIMP AI Settings")
    dialog.add_button("_Cancel", Gtk.ResponseType.CANCEL)
    dialog.add_button("_Save", Gtk.ResponseType.OK)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    box.set_border_width(12)
    dialog.get_content_area().add(box)

    _add_label(box, "ZenMux API key")
    api_key = Gtk.Entry()
    api_key.set_visibility(False)
    api_key.set_placeholder_text("ZenMux API key")
    api_key.set_text(existing_key)
    box.pack_start(api_key, False, False, 0)
    invite = Gtk.LinkButton.new_with_label(
        "https://zenmux.ai/invite/GBQMC5",
        "No API key yet? Create one with the ZenMux invite link",
    )
    invite.set_halign(Gtk.Align.START)
    box.pack_start(invite, False, False, 0)

    _add_label(box, "Default model")
    model = Gtk.ComboBoxText()
    choose_model(model, config["default_model"])
    box.pack_start(model, False, False, 0)

    _add_label(box, "OpenAI-compatible base URL")
    openai_base_url = Gtk.Entry()
    openai_base_url.set_text(config["openai_base_url"])
    box.pack_start(openai_base_url, False, False, 0)

    _add_label(box, "Vertex AI base URL")
    vertex_base_url = Gtk.Entry()
    vertex_base_url.set_text(config["vertex_base_url"])
    box.pack_start(vertex_base_url, False, False, 0)

    _add_label(box, "Inpaint prompt template")
    inpaint_template = Gtk.TextView()
    inpaint_template.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    inpaint_template.set_accepts_tab(False)
    inpaint_template.set_left_margin(6)
    inpaint_template.set_right_margin(6)
    inpaint_template.set_top_margin(6)
    inpaint_template.set_bottom_margin(6)
    _set_text_view_value(inpaint_template, config["inpaint_prompt_template"])

    inpaint_scroll = Gtk.ScrolledWindow()
    inpaint_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    inpaint_scroll.set_min_content_height(110)
    inpaint_scroll.set_shadow_type(Gtk.ShadowType.IN)
    inpaint_scroll.add(inpaint_template)
    box.pack_start(inpaint_scroll, True, True, 0)

    _add_label(box, "Visual selection prompt template (Qwen/Gemini)")
    qwen_template = Gtk.TextView()
    qwen_template.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    qwen_template.set_accepts_tab(False)
    qwen_template.set_left_margin(6)
    qwen_template.set_right_margin(6)
    qwen_template.set_top_margin(6)
    qwen_template.set_bottom_margin(6)
    _set_text_view_value(qwen_template, config["qwen_selection_prompt_template"])

    qwen_scroll = Gtk.ScrolledWindow()
    qwen_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    qwen_scroll.set_min_content_height(72)
    qwen_scroll.set_shadow_type(Gtk.ShadowType.IN)
    qwen_scroll.add(qwen_template)
    box.pack_start(qwen_scroll, True, True, 0)

    response = _run_dialog(dialog)
    result = None
    if response == Gtk.ResponseType.OK:
        result = {
            "api_key": api_key.get_text().strip(),
            "default_model": model.get_active_text(),
            "openai_base_url": openai_base_url.get_text().strip(),
            "vertex_base_url": vertex_base_url.get_text().strip(),
            "inpaint_prompt_template": _text_view_value(inpaint_template),
            "qwen_selection_prompt_template": _text_view_value(qwen_template),
        }
    dialog.destroy()
    return result
