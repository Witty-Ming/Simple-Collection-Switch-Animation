import bpy


def _new_drag_state():
    return {
        "active": False,
        "fading": False,
        "alpha": 1.0,
        "start": -1,        # index of the row being dragged
        "target": -1,       # index it would be dropped at
        "count": 0,
        "weights": [],      # animated gap size (0..1) for every drop position
        "ghost_y": 0.0,     # cursor y in region space
        "region": 0,
        "name": "",
        "color_tag": "NONE",
        "visible": None,
    }


# Shared drag state read by the panel (layout) and the GPU overlay (ghost row).
DRAG_STATE = _new_drag_state()


def reset_drag_state():
    DRAG_STATE.clear()
    DRAG_STATE.update(_new_drag_state())


# Approximate height of one layer row in pixels at UI scale 1.0.
ROW_HEIGHT_PX = 28.0


def _item_index(item):
    path = item.path_from_id()
    try:
        return int(path[path.rindex("[") + 1:path.rindex("]")])
    except ValueError:
        return -1


def _get_drag_handle(self):
    return False


def _set_drag_handle(self, value):
    # Toggle buttons fire on mouse PRESS, so the drag starts while the
    # mouse button is still held down (real press-drag-release behaviour).
    if DRAG_STATE["active"]:
        return
    index = _item_index(self)
    if index < 0:
        return
    bpy.ops.ec.drag_history("INVOKE_DEFAULT", index=index)


class CollectionHistoryItem(bpy.types.PropertyGroup):
    collection: bpy.props.PointerProperty(
        type=bpy.types.Collection,
        name="Collection",
        description="Recorded collection",
    )
    drag_handle: bpy.props.BoolProperty(
        name="Reorder Recorded Collection",
        description="Press and drag up or down to reorder this collection",
        get=_get_drag_handle,
        set=_set_drag_handle,
        options={"SKIP_SAVE"},
    )
