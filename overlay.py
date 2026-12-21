"""GPU overlay that draws the floating "ghost" row while a collection is being dragged."""

import math

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader

from . import properties

_handle = None
_shader = None


def _get_shader():
    global _shader
    if _shader is None:
        _shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    return _shader


def _rounded_rect_points(x, y, w, h, r, segments=6):
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    corners = (
        (x + w - r, y + r, -90.0),
        (x + w - r, y + h - r, 0.0),
        (x + r, y + h - r, 90.0),
        (x + r, y + r, 180.0),
    )
    points = []
    for cx, cy, start in corners:
        for step in range(segments + 1):
            angle = math.radians(start + 90.0 * step / segments)
            points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return points


def _fill_rounded_rect(x, y, w, h, r, color):
    points = _rounded_rect_points(x, y, w, h, r)
    vertices = [(x + w / 2.0, y + h / 2.0)] + points + [points[0]]
    shader = _get_shader()
    batch = batch_for_shader(shader, "TRI_FAN", {"pos": vertices})
    shader.uniform_float("color", color)
    batch.draw(shader)


def _stroke_rounded_rect(x, y, w, h, r, color, width=1.0):
    points = _rounded_rect_points(x, y, w, h, r)
    points.append(points[0])
    shader = _get_shader()
    batch = batch_for_shader(shader, "LINE_STRIP", {"pos": points})
    gpu.state.line_width_set(width)
    shader.uniform_float("color", color)
    batch.draw(shader)
    gpu.state.line_width_set(1.0)


def _theme_colors(context):
    """Pick ghost colours from the active theme, with safe fallbacks."""
    inner = (0.28, 0.28, 0.28)
    outline = (0.08, 0.08, 0.08)
    text = (0.9, 0.9, 0.9)
    accent = (0.28, 0.45, 0.7)
    try:
        ui = context.preferences.themes[0].user_interface
        inner = tuple(ui.wcol_list_item.inner_sel)[:3]
        outline = tuple(ui.wcol_regular.outline)[:3]
        text = tuple(ui.wcol_regular.text)[:3]
        accent = tuple(ui.wcol_toggle.inner_sel)[:3]
    except (AttributeError, IndexError, TypeError):
        pass
    return inner, outline, text, accent


def _collection_color(context, color_tag):
    if color_tag and color_tag.startswith("COLOR_"):
        try:
            index = int(color_tag[-2:]) - 1
            return tuple(context.preferences.themes[0].collection_color[index].color)[:3]
        except (AttributeError, IndexError, ValueError):
            pass
    return None


def _fit_text(font_id, text, max_width):
    if blf.dimensions(font_id, text)[0] <= max_width:
        return text
    while len(text) > 1 and blf.dimensions(font_id, text + "...")[0] > max_width:
        text = text[:-1]
    return text + "..."


def _draw():
    state = properties.DRAG_STATE
    alpha = state["alpha"]
    if alpha <= 0.0 or not (state["active"] or state["fading"]):
        return

    context = bpy.context
    region = context.region
    if region is None or region.as_pointer() != state["region"]:
        return

    scale = context.preferences.system.ui_scale
    height = (properties.ROW_HEIGHT_PX - 3.0) * scale
    left = 19.0 * scale
    width = region.width - left - 14.0 * scale
    y = max(0.0, min(region.height - height, state["ghost_y"] - height / 2.0))
    radius = 4.0 * scale

    inner, outline, text_color, accent = _theme_colors(context)

    gpu.state.blend_set("ALPHA")

    # Soft drop shadow
    for i in range(1, 6):
        grow = i * 1.6 * scale
        _fill_rounded_rect(
            left - grow, y - grow - 2.0 * scale, width + 2 * grow, height + 2 * grow,
            radius + grow, (0.0, 0.0, 0.0, 0.07 * alpha),
        )

    _fill_rounded_rect(left, y, width, height, radius, (*inner, 0.97 * alpha))
    _stroke_rounded_rect(left, y, width, height, radius, (*accent, alpha), 1.5)

    # Grip dots
    dot = 1.5 * scale
    gx = left + 7.0 * scale
    for col in range(2):
        for row in range(3):
            cx = gx + col * 4.0 * scale
            cy = y + height / 2.0 + (row - 1) * 4.0 * scale
            _fill_rounded_rect(cx - dot, cy - dot, dot * 2, dot * 2, dot, (*text_color, 0.7 * alpha))

    # Eye (visibility)
    ex = left + 24.0 * scale
    ey = y + height / 2.0
    eye_alpha = alpha if state["visible"] is not False else 0.35 * alpha
    _fill_rounded_rect(ex, ey - 4.0 * scale, 13.0 * scale, 8.0 * scale, 4.0 * scale, (*text_color, eye_alpha))
    _fill_rounded_rect(ex + 4.5 * scale, ey - 2.2 * scale, 4.4 * scale, 4.4 * scale, 2.2 * scale, (*inner, alpha))

    # Collection colour swatch
    sx = left + 44.0 * scale
    swatch = 12.0 * scale
    swatch_color = _collection_color(context, state["color_tag"]) or text_color
    _fill_rounded_rect(sx, y + (height - swatch) / 2.0, swatch, swatch, 2.0 * scale, (*swatch_color, alpha))

    # Name
    font_id = 0
    blf.size(font_id, 11.0 * scale)
    tx = sx + swatch + 7.0 * scale
    label = _fit_text(font_id, state["name"], left + width - tx - 8.0 * scale)
    _, text_height = blf.dimensions(font_id, "Ag")
    blf.position(font_id, tx, y + (height - text_height) / 2.0 + 1.0 * scale, 0)
    text_alpha = alpha if state["visible"] is not False else 0.55 * alpha
    blf.color(font_id, *text_color, text_alpha)
    blf.draw(font_id, label)

    gpu.state.blend_set("NONE")


def ensure_handler():
    global _handle
    if _handle is None:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "UI", "POST_PIXEL")


def remove_handler():
    global _handle
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "UI")
        _handle = None


def redraw_ui():
    wm = bpy.context.window_manager
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                for region in area.regions:
                    region.tag_redraw()


def _fade_step():
    state = properties.DRAG_STATE
    if state["active"]:
        return None
    state["alpha"] -= 0.14
    if state["alpha"] <= 0.0:
        state["alpha"] = 0.0
        state["fading"] = False
        remove_handler()
        redraw_ui()
        return None
    redraw_ui()
    return 0.016


def start_fade():
    properties.DRAG_STATE["fading"] = True
    bpy.app.timers.register(_fade_step, first_interval=0.0)


def shutdown():
    properties.reset_drag_state()
    remove_handler()
