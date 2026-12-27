"""Import a generated GLB, then frame it once Blender has created its windows."""

import sys

import bpy


def frame():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                region = next(r for r in area.regions if r.type == "WINDOW")
                with bpy.context.temp_override(window=window, area=area, region=region):
                    bpy.ops.view3d.view_all(use_all_regions=False)
                    area.spaces.active.shading.type = "MATERIAL"


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
if not bpy.app.background:
    bpy.app.timers.register(frame)
