import bpy
from bpy.app.translations import pgettext_iface as iface_

from . import properties

ROW_SCALE = 0.9


def _collection_visibility_state(collection):
    """返回集合物体的统一可见状态；混合状态或空集合返回 None。"""
    states = set()
    pending = [collection]
    visited_collections = set()
    visited_objects = set()

    while pending:
        current = pending.pop()
        collection_key = current.as_pointer()
        if collection_key in visited_collections:
            continue
        visited_collections.add(collection_key)

        for obj in current.objects:
            object_key = obj.as_pointer()
            if object_key in visited_objects:
                continue
            visited_objects.add(object_key)
            states.add(not obj.hide_viewport)
            if len(states) > 1:
                return None

        pending.extend(current.children)

    return next(iter(states), None)


def _draw_row(column, index, item):
    box = column.box()
    row = box.row(align=True)
    row.scale_y = ROW_SCALE

    # Drag handle (toggle button: fires on press, so drag starts at once)
    row.prop(item, "drag_handle", text="", icon="GRIP", emboss=False)

    collection = item.collection
    if collection is None:
        row.label(text=iface_("<Missing Collection>"), icon="ERROR")
        row.operator("ec.remove_history", text="", icon="X", emboss=False).index = index
        return

    visibility_state = _collection_visibility_state(collection)

    # Single eye toggle (like a Photoshop layer)
    eye = row.row(align=True)
    eye.active = visibility_state is not None
    toggle = eye.operator(
        "ec.sync_visibility_keyframe",
        text="",
        icon="HIDE_ON" if visibility_state is False else "HIDE_OFF",
        emboss=False,
    )
    toggle.target_collection_name = collection.name
    toggle.mode = "HIDE" if visibility_state is True else "SHOW"

    # Collection name (double-click to rename), colour tag as icon
    name_row = row.row(align=True)
    name_row.active = visibility_state is not False
    color_tag = getattr(collection, "color_tag", "NONE")
    icon = (
        "OUTLINER_COLLECTION"
        if color_tag in {"NONE", ""}
        else "COLLECTION_" + color_tag
    )
    name_row.prop(collection, "name", text="", icon=icon, emboss=False)

    clear = row.operator(
        "ec.clear_visibility_animation",
        text="",
        icon="TRASH",
        emboss=False,
    )
    clear.target_collection_name = collection.name

    row.operator("ec.remove_history", text="", icon="X", emboss=False).index = index


class EC_PT_main_panel(bpy.types.Panel):
    bl_label = "Easy Collection"
    bl_idname = "EC_PT_main_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Easy Collection"

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        layout.prop_search(
            scene,
            "ec_target_collection_name",
            bpy.data,
            "collections",
            text=iface_("Collection"),
            icon="OUTLINER_COLLECTION",
        )

        row = layout.row()
        row.scale_y = 1.4
        operator = row.operator(
            "ec.sync_visibility_keyframe",
            text=iface_("Keyframe Collection"),
            icon="KEY_HLT",
        )
        operator.target_collection_name = scene.ec_target_collection_name
        operator.mode = "SYNC"

        if not scene.ec_collection_history:
            return

        layout.separator()
        layout.label(text=iface_("Recorded Collections"), icon="BOOKMARKS")

        # Layer-style stack: aligned boxes sit flush against each other.
        column = layout.column(align=True)
        history = scene.ec_collection_history
        state = properties.DRAG_STATE

        if state["active"] and state["count"] == len(history):
            # While dragging: the held row is drawn as a ghost by the overlay.
            # Here it becomes an animated gap that slides between the rows.
            others = [i for i in range(len(history)) if i != state["start"]]
            for position, weight in enumerate(state["weights"]):
                if weight > 0.03:
                    gap = column.row()
                    gap.scale_y = 1.4 * weight
                    gap.label(text="")
                if position < len(others):
                    _draw_row(column, others[position], history[others[position]])
        else:
            for index, item in enumerate(history):
                _draw_row(column, index, item)
