import bpy


class CollectionHistoryItem(bpy.types.PropertyGroup):
    collection: bpy.props.PointerProperty(
        type=bpy.types.Collection,
        name="Collection",
        description="Recorded collection",
    )


# Shared drag state: index of the row currently being reordered (-1 = none).
DRAG_STATE = {"index": -1}

# Approximate height of one layer row in pixels at UI scale 1.0.
ROW_HEIGHT_PX = 28.0
