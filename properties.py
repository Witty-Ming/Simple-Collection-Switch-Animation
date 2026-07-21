import bpy


class CollectionHistoryItem(bpy.types.PropertyGroup):
    collection: bpy.props.PointerProperty(
        type=bpy.types.Collection,
        name="Collection",
        description="Recorded collection",
    )
