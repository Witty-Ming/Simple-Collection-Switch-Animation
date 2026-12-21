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

        dragging_index = properties.DRAG_STATE["index"]

        # Layer-style stack: aligned boxes sit flush against each other.
        column = layout.column(align=True)
        for index, item in enumerate(scene.ec_collection_history):
            box = column.box()
            row = box.row(align=True)
            row.scale_y = ROW_SCALE

            # Drag handle
            grip = row.operator(
                "ec.drag_history",
                text="",
                icon="GRIP",
                emboss=False,
                depress=(index == dragging_index),
            )
            grip.index = index

            collection = item.collection
            if collection is None:
                row.label(text=iface_("<Missing Collection>"), icon="ERROR")
                row.operator("ec.remove_history", text="", icon="X", emboss=False).index = index
                continue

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
