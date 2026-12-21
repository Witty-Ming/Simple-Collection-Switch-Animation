import bpy


# Shared drag state: index of the row currently being reordered (-1 = none).
DRAG_STATE = {"index": -1}

# Approximate height of one layer row in pixels at UI scale 1.0.
ROW_HEIGHT_PX = 28.0


def _item_index(item):
    path = item.path_from_id()
    try:
        return int(path[path.rindex("[") + 1:path.rindex("]")])
    except ValueError:
        return -1


def _get_drag_handle(self):
    index = _item_index(self)
    return index >= 0 and DRAG_STATE["index"] == index


def _set_drag_handle(self, value):
    # Toggle buttons fire on mouse PRESS, so the drag starts while the
    # mouse button is still held down (real press-drag-release behaviour).
    if DRAG_STATE["index"] != -1:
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
