import bpy

from . import operators
from . import overlay
from . import properties
from . import translation
from . import ui


bl_info = {
    "name": "Easy Collection Visibility Keyframes",
    "author": "WittyMing",
    "version": (1, 1, 1),
    "blender": (5, 0, 0),
    "location": "3D View > Sidebar > Easy Collection",
    "description": "Synchronize collection viewport and render visibility, then insert keyframes",
    "category": "Animation",
    "support": "COMMUNITY",
}


PROPERTY_CLASSES = (
    properties.CollectionHistoryItem,
)

OPERATOR_CLASSES = (
    operators.EC_OT_sync_visibility_keyframe,
    operators.EC_OT_clear_visibility_animation,
    operators.EC_OT_remove_history,
    operators.EC_OT_drag_history,
)

PANEL_CLASSES = (
    ui.EC_PT_main_panel,
)


def register():
    translation.register()

    for cls in PROPERTY_CLASSES:
        bpy.utils.register_class(cls)

    bpy.types.Scene.ec_collection_history = bpy.props.CollectionProperty(
        type=properties.CollectionHistoryItem,
    )
    bpy.types.Scene.ec_target_collection_name = bpy.props.StringProperty(
        name="Collection",
        description="Collection selected for visibility keyframing",
        default="",
    )

    for cls in OPERATOR_CLASSES:
        bpy.utils.register_class(cls)

    for cls in PANEL_CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    overlay.shutdown()

    for cls in reversed(PANEL_CLASSES):
        bpy.utils.unregister_class(cls)

    for cls in reversed(OPERATOR_CLASSES):
        bpy.utils.unregister_class(cls)

    if hasattr(bpy.types.Scene, "ec_collection_history"):
        del bpy.types.Scene.ec_collection_history
    if hasattr(bpy.types.Scene, "ec_target_collection_name"):
        del bpy.types.Scene.ec_target_collection_name

    for cls in reversed(PROPERTY_CLASSES):
        bpy.utils.unregister_class(cls)

    translation.unregister()


if __name__ == "__main__":
    register()
