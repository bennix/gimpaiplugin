import tempfile
from pathlib import Path
import struct
import zlib


class GimpIOError(RuntimeError):
    pass


def _set_property(config, name, value, context, required=True):
    try:
        config.set_property(name, value)
    except Exception as exc:
        if required:
            raise GimpIOError(f"{context}: could not set '{name}'") from exc
        return False
    return True


def _result_detail(result):
    details = []
    for index in range(1, 4):
        try:
            value = result.index(index)
        except Exception:
            continue
        if value:
            details.append(str(value))
    if details:
        return "; ".join(details)
    return "no PDB error detail available"


def _png_chunk(kind, data):
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    )


def write_grayscale_png(file_path, width, height, pixel_rows):
    raw = bytearray()
    for row in pixel_rows:
        if len(row) != width:
            raise GimpIOError("Could not create selection mask: row width mismatch")
        raw.append(0)
        raw.extend(row)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    data = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw)))
        + _png_chunk(b"IEND", b"")
    )
    try:
        Path(file_path).write_bytes(data)
    except Exception as exc:
        raise GimpIOError(f"Could not write selection mask: {file_path}") from exc
    return Path(file_path)


def _png_color_info(color_type):
    if color_type == 2:
        return 3
    if color_type == 6:
        return 4
    raise GimpIOError(f"Could not annotate PNG: unsupported color type {color_type}")


def _unfilter_png_rows(raw, width, height, channels):
    stride = width * channels
    rows = []
    offset = 0
    previous = bytearray(stride)
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        current = bytearray(raw[offset:offset + stride])
        offset += stride
        for index in range(stride):
            left = current[index - channels] if index >= channels else 0
            up = previous[index]
            up_left = previous[index - channels] if index >= channels else 0
            if filter_type == 1:
                current[index] = (current[index] + left) & 0xFF
            elif filter_type == 2:
                current[index] = (current[index] + up) & 0xFF
            elif filter_type == 3:
                current[index] = (current[index] + ((left + up) // 2)) & 0xFF
            elif filter_type == 4:
                predictor = left + up - up_left
                pa = abs(predictor - left)
                pb = abs(predictor - up)
                pc = abs(predictor - up_left)
                predicted = left if pa <= pb and pa <= pc else up if pb <= pc else up_left
                current[index] = (current[index] + predicted) & 0xFF
            elif filter_type != 0:
                raise GimpIOError(f"Could not annotate PNG: unsupported filter {filter_type}")
        rows.append(current)
        previous = current
    return rows


def _write_color_png(file_path, width, height, color_type, rows):
    raw = bytearray()
    for row in rows:
        raw.append(0)
        raw.extend(row)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    data = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw)))
        + _png_chunk(b"IEND", b"")
    )
    Path(file_path).write_bytes(data)
    return Path(file_path)


def annotate_png_rectangle(file_path, bounds, color=(255, 0, 0), thickness=5):
    data = Path(file_path).read_bytes()
    offset = 8
    width = height = color_type = bit_depth = None
    compressed = bytearray()
    while offset < len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        kind = data[offset + 4:offset + 8]
        chunk = data[offset + 8:offset + 8 + length]
        offset += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type, compression, filter_method, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
            if bit_depth != 8 or compression != 0 or filter_method != 0 or interlace != 0:
                raise GimpIOError("Could not annotate PNG: unsupported PNG format")
        elif kind == b"IDAT":
            compressed.extend(chunk)
        elif kind == b"IEND":
            break

    channels = _png_color_info(color_type)
    rows = _unfilter_png_rows(zlib.decompress(bytes(compressed)), width, height, channels)
    x, y, rect_width, rect_height = bounds
    x1 = max(0, min(width - 1, x))
    y1 = max(0, min(height - 1, y))
    x2 = max(0, min(width - 1, x + rect_width - 1))
    y2 = max(0, min(height - 1, y + rect_height - 1))
    red = bytes((color[0], color[1], color[2], 255)[:channels])

    for yy in range(y1, y2 + 1):
        for xx in range(x1, x2 + 1):
            if xx < x1 + thickness or xx > x2 - thickness or yy < y1 + thickness or yy > y2 - thickness:
                start = xx * channels
                rows[yy][start:start + channels] = red
    return _write_color_png(file_path, width, height, color_type, rows)


def write_temp_image_bytes(image_bytes, suffix=".png"):
    try:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    except Exception as exc:
        raise GimpIOError("Could not create temporary image file") from exc

    path = Path(tmp.name)
    write_error = None
    close_error = None
    try:
        try:
            tmp.write(image_bytes)
        except Exception as exc:
            write_error = exc
    finally:
        try:
            tmp.close()
        except Exception as exc:
            close_error = exc

    if write_error is not None:
        raise GimpIOError(f"Could not write temporary image file: {path}") from write_error
    if close_error is not None:
        raise GimpIOError(f"Could not close temporary image file: {path}") from close_error
    return path


def import_file_as_layer(Gimp, Gio, image, file_path, layer_name):
    try:
        gfile = Gio.File.new_for_path(str(file_path))
        layer = Gimp.file_load_layer(Gimp.RunMode.NONINTERACTIVE, image, gfile)
        if layer is None:
            raise GimpIOError(f"Could not import generated image: {file_path}")
        layer.set_name(layer_name)
        image.insert_layer(layer, None, 0)
        return layer
    except GimpIOError:
        raise
    except Exception as exc:
        raise GimpIOError(f"Could not import generated image: {file_path}") from exc


def apply_current_selection_to_layer(Gimp, layer):
    try:
        mask = layer.create_mask(Gimp.AddMaskType.SELECTION)
        if mask is None:
            raise GimpIOError("Could not create a layer mask from the current selection")
        layer.add_mask(mask)
        layer.remove_mask(Gimp.MaskApplyMode.APPLY)
    except GimpIOError:
        raise
    except Exception as exc:
        raise GimpIOError("Could not constrain generated layer to the current selection") from exc


def fit_layer_to_image(layer, image):
    try:
        layer.scale(image.get_width(), image.get_height(), False)
        layer.set_offsets(0, 0)
    except Exception as exc:
        raise GimpIOError("Could not align generated layer to the source image") from exc


def export_visible_image_to_png(Gimp, Gio, image, file_path):
    export_image = None
    try:
        export_image = image.duplicate()
        if export_image is None:
            raise GimpIOError("Could not duplicate image for visible context")
        merged_layer = export_image.merge_visible_layers(Gimp.MergeType.CLIP_TO_IMAGE)
        if merged_layer is None:
            raise GimpIOError("Could not merge visible layers for visible context")
        if not Gimp.Selection.all(export_image):
            raise GimpIOError("Could not select visible context")
        return export_drawables_to_png(Gimp, Gio, export_image, [merged_layer], file_path)
    except GimpIOError:
        raise
    except Exception as exc:
        raise GimpIOError(f"Could not export visible image context: {file_path}") from exc
    finally:
        if export_image is not None:
            export_image.delete()


def export_visible_image_with_selection_box_to_png(Gimp, Gio, image, file_path, bounds):
    export_visible_image_to_png(Gimp, Gio, image, file_path)
    thickness = max(4, min(12, max(image.get_width(), image.get_height()) // 240))
    return annotate_png_rectangle(file_path, bounds, thickness=thickness)


def export_drawables_to_png(Gimp, Gio, image, drawables, file_path):
    try:
        pdb_proc = Gimp.get_pdb().lookup_procedure("file-png-export")
        if pdb_proc is None:
            raise GimpIOError("GIMP PNG export procedure is not available")

        context = f"Could not configure PNG export: {file_path}"
        pdb_config = pdb_proc.create_config()
        _set_property(pdb_config, "run-mode", Gimp.RunMode.NONINTERACTIVE, context)
        _set_property(pdb_config, "image", image, context)
        _set_property(pdb_config, "file", Gio.File.new_for_path(str(file_path)), context)
        _set_property(pdb_config, "options", None, context)

        _set_property(pdb_config, "interlaced", False, context, required=False)
        _set_property(pdb_config, "compression", 6, context, required=False)
        _set_property(pdb_config, "bkgd", False, context, required=False)
        _set_property(pdb_config, "offs", False, context, required=False)
        _set_property(pdb_config, "phys", False, context, required=False)
        _set_property(pdb_config, "time", False, context, required=False)
        _set_property(pdb_config, "save-transparent", True, context, required=False)
        _set_property(pdb_config, "optimize-palette", False, context, required=False)
        _set_property(pdb_config, "format", "auto", context, required=False)

        result = pdb_proc.run(pdb_config)
        try:
            status = result.index(0)
        except Exception as exc:
            raise GimpIOError(f"Could not read PNG export result: {file_path}") from exc
        if status != Gimp.PDBStatusType.SUCCESS:
            detail = _result_detail(result)
            raise GimpIOError(f"Could not export PNG: {file_path}: {detail}")
        return Path(file_path)
    except GimpIOError:
        raise
    except Exception as exc:
        raise GimpIOError(f"Could not export PNG: {file_path}") from exc


def export_selection_mask_to_png(Gimp, Gio, image, file_path, crop_bounds=None):
    try:
        selection = image.get_selection()
        if selection is None:
            raise GimpIOError("Could not read the current selection")

        success, non_empty, selection_x1, selection_y1, selection_x2, selection_y2 = selection.bounds(image)
        if not success or not non_empty:
            raise GimpIOError("Could not read the current selection bounds")

        if crop_bounds is None:
            crop_x, crop_y = 0, 0
            width = image.get_width()
            height = image.get_height()
        else:
            crop_x, crop_y, width, height = crop_bounds

        rows = []
        for local_y in range(height):
            y = crop_y + local_y
            row = bytearray(width)
            if selection_y1 <= y < selection_y2:
                start_x = max(crop_x, selection_x1)
                end_x = min(crop_x + width, selection_x2)
                for x in range(start_x, end_x):
                    row[x - crop_x] = int(
                        max(0.0, min(1.0, selection.get_pixel(x, y).get_rgba()[0])) * 255
                    )
            rows.append(row)
        return write_grayscale_png(file_path, width, height, rows)
    except GimpIOError:
        raise
    except Exception as exc:
        raise GimpIOError(f"Could not export selection mask: {file_path}") from exc


def create_image_from_file(Gimp, Gio, file_path):
    try:
        gfile = Gio.File.new_for_path(str(file_path))
        image = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, gfile)
        if image is None:
            raise GimpIOError(f"Could not create image from generated file: {file_path}")
        display = Gimp.Display.new(image)
        return image, display
    except GimpIOError:
        raise
    except Exception as exc:
        raise GimpIOError(f"Could not create image from generated file: {file_path}") from exc
