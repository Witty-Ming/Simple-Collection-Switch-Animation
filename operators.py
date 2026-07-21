import logging

import bpy
from bpy.app.translations import pgettext_iface as iface_


LOGGER = logging.getLogger(__name__)
VISIBILITY_DATA_PATHS = {"hide_viewport", "hide_render"}


def _visibility_mode_items(self, context):
    return (
        (
            "SYNC",
            "Match Render to Viewport",
            "Set render visibility to match viewport visibility",
        ),
        (
            "SHOW",
            "Show and Keyframe",
            "Show all objects and insert visibility keyframes",
        ),
        (
            "HIDE",
            "Hide and Keyframe",
            "Hide all objects and insert visibility keyframes",
        ),
    )


def _iter_collection_objects(collection):
    """递归遍历集合中的物体，并避免链接集合导致重复处理。"""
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
            yield obj

        pending.extend(current.children)


def _find_selected_outliner_collection(context):
    """从所有窗口的大纲视图中查找第一个选中的集合。"""
    window_manager = getattr(context, "window_manager", None)
    if window_manager is None:
        return None

    for window in window_manager.windows:
        screen = window.screen
        for area in screen.areas:
            if area.type != "OUTLINER":
                continue

            region = next(
                (item for item in area.regions if item.type == "WINDOW"),
                None,
            )
            if region is None:
                continue

            try:
                with context.temp_override(
                    window=window,
                    screen=screen,
                    area=area,
                    region=region,
                ):
                    for data_block in getattr(bpy.context, "selected_ids", ()):
                        if isinstance(data_block, bpy.types.Collection):
                            return data_block
            except (AttributeError, RuntimeError):
                LOGGER.exception("读取大纲视图选中集合失败")

    return None


def _get_target_collection(context, collection_name):
    if collection_name:
        return bpy.data.collections.get(collection_name)
    return _find_selected_outliner_collection(context)


def _iter_action_fcurve_collections(obj):
    """兼容旧版 Action 与 Blender 5.x 分层 Action 的 F-Curve 容器。"""
    animation_data = obj.animation_data
    if animation_data is None or animation_data.action is None:
        return

    action = animation_data.action
    try:
        legacy_fcurves = getattr(action, "fcurves", None)
    except RuntimeError:
        legacy_fcurves = None
    if legacy_fcurves is not None:
        yield legacy_fcurves

    action_slot = getattr(animation_data, "action_slot", None)
    layers = getattr(action, "layers", None)
    if action_slot is None or layers is None:
        return

    for layer in layers:
        for strip in getattr(layer, "strips", ()):
            channelbag = None
            get_channelbag = getattr(strip, "channelbag", None)
            if callable(get_channelbag):
                try:
                    channelbag = get_channelbag(action_slot, ensure=False)
                except TypeError:
                    channelbag = get_channelbag(action_slot)
                except RuntimeError:
                    LOGGER.exception("读取分层 Action 通道失败")

            if channelbag is not None:
                fcurves = getattr(channelbag, "fcurves", None)
                if fcurves is not None:
                    yield fcurves

            # 保留对早期分层 Action API 形态的兼容。
            for fallback_channelbag in getattr(strip, "channelbags", ()):
                fcurves = getattr(fallback_channelbag, "fcurves", None)
                if fcurves is not None:
                    yield fcurves


def _remove_visibility_animation(obj):
    removed_count = 0
    visited_fcurves = set()

    for fcurves in _iter_action_fcurve_collections(obj):
        for fcurve in list(fcurves):
            fcurve_key = fcurve.as_pointer()
            if fcurve_key in visited_fcurves:
                continue
            visited_fcurves.add(fcurve_key)

            if fcurve.data_path not in VISIBILITY_DATA_PATHS:
                continue

            fcurves.remove(fcurve)
            removed_count += 1

    return removed_count


class EC_OT_sync_visibility_keyframe(bpy.types.Operator):
    bl_idname = "ec.sync_visibility_keyframe"
    bl_label = "Sync Visibility Keyframes"
    bl_description = "Synchronize collection visibility and insert keyframes"
    bl_options = {"REGISTER", "UNDO"}

    target_collection_name: bpy.props.StringProperty(
        name="Target Collection Name",
        description="Collection data-block name",
        default="",
        options={"HIDDEN"},
    )

    mode: bpy.props.EnumProperty(
        name="Mode",
        items=_visibility_mode_items,
        options={"HIDDEN"},
    )

    @classmethod
    def description(cls, context, properties):
        descriptions = {
            "SHOW": "Show the collection and insert visibility keyframes",
            "HIDE": "Hide the collection and insert visibility keyframes",
            "SYNC": "Match render visibility to viewport visibility and insert keyframes",
        }
        mode = getattr(properties, "mode", "SYNC")
        return iface_(descriptions.get(mode, cls.bl_description))

    def execute(self, context):
        target_collection = _get_target_collection(
            context,
            self.target_collection_name,
        )

        if target_collection is None:
            if self.target_collection_name:
                message = iface_("Collection not found: {name}").format(
                    name=self.target_collection_name,
                )
            else:
                message = iface_("No collection is selected in an Outliner")
            self.report({"ERROR"}, message)
            return {"CANCELLED"}

        processed_count = 0
        failed_objects = []

        for obj in _iter_collection_objects(target_collection):
            try:
                if self.mode == "SHOW":
                    obj.hide_viewport = False
                    obj.hide_render = False
                elif self.mode == "HIDE":
                    obj.hide_viewport = True
                    obj.hide_render = True
                else:
                    obj.hide_render = obj.hide_viewport

                obj.keyframe_insert(data_path="hide_viewport")
                obj.keyframe_insert(data_path="hide_render")
                processed_count += 1
            except (AttributeError, RuntimeError, TypeError, ValueError):
                failed_objects.append(obj.name)
                LOGGER.exception("处理物体可见性关键帧失败：%s", obj.name)

        history = context.scene.ec_collection_history
        if not any(item.collection == target_collection for item in history):
            item = history.add()
            item.collection = target_collection

        report_templates = {
            "SHOW": "Shown and keyed {count} objects in {name}",
            "HIDE": "Hidden and keyed {count} objects in {name}",
            "SYNC": "Synced and keyed {count} objects in {name}",
        }
        self.report(
            {"INFO"},
            iface_(report_templates[self.mode]).format(
                count=processed_count,
                name=target_collection.name,
            ),
        )

        if failed_objects:
            self.report(
                {"WARNING"},
                iface_(
                    "Failed to process {count} objects; see the system console for details"
                ).format(count=len(failed_objects)),
            )

        return {"FINISHED"}


class EC_OT_clear_visibility_animation(bpy.types.Operator):
    bl_idname = "ec.clear_visibility_animation"
    bl_label = "Clear Visibility Animation"
    bl_description = "Delete viewport and render visibility animation from this collection"
    bl_options = {"REGISTER", "UNDO"}

    target_collection_name: bpy.props.StringProperty(
        name="Target Collection Name",
        description="Collection data-block name",
        options={"HIDDEN"},
    )

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        target_collection = bpy.data.collections.get(self.target_collection_name)
        if target_collection is None:
            self.report(
                {"ERROR"},
                iface_("Collection not found: {name}").format(
                    name=self.target_collection_name,
                ),
            )
            return {"CANCELLED"}

        removed_count = 0
        affected_objects = 0
        failed_objects = []

        for obj in _iter_collection_objects(target_collection):
            try:
                object_removed_count = _remove_visibility_animation(obj)
                removed_count += object_removed_count
                if object_removed_count:
                    affected_objects += 1
            except (AttributeError, RuntimeError, TypeError, ValueError):
                failed_objects.append(obj.name)
                LOGGER.exception("清除物体可见性动画失败：%s", obj.name)

        if removed_count:
            message = iface_(
                "Removed {curves} visibility animation channels from {objects} objects in {name}"
            ).format(
                curves=removed_count,
                objects=affected_objects,
                name=target_collection.name,
            )
        else:
            message = iface_("No visibility animation found in {name}").format(
                name=target_collection.name,
            )
        self.report({"INFO"}, message)

        if failed_objects:
            self.report(
                {"WARNING"},
                iface_(
                    "Failed to clear animation from {count} objects; see the system console for details"
                ).format(count=len(failed_objects)),
            )

        return {"FINISHED"}


class EC_OT_remove_history(bpy.types.Operator):
    bl_idname = "ec.remove_history"
    bl_label = "Remove History Item"
    bl_description = "Remove this collection from history without changing animation"
    bl_options = {"REGISTER", "UNDO"}

    index: bpy.props.IntProperty(options={"HIDDEN"})

    def execute(self, context):
        history = context.scene.ec_collection_history
        if not 0 <= self.index < len(history):
            self.report({"ERROR"}, iface_("History item no longer exists"))
            return {"CANCELLED"}

        collection = history[self.index].collection
        collection_name = collection.name if collection else iface_("<Missing Collection>")
        history.remove(self.index)

        self.report(
            {"INFO"},
            iface_("Removed from history: {name}").format(name=collection_name),
        )
        return {"FINISHED"}
