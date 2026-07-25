import os
import subprocess
import json
from pathlib import Path
from .base import AnimationEngine, EngineResult
from ..tools import get_blender_path, TOOLS_DIR
from .templates import get_template_script


BLENDER_SCRIPTS_DIR = Path(__file__).parent.parent.parent / "assets" / "blender_scripts"


class BlenderEngine(AnimationEngine):
    """3D animation engine using Blender's Python API in headless mode."""

    @property
    def name(self) -> str:
        return "Blender"

    def is_available(self) -> bool:
        return get_blender_path() is not None

    async def generate(
        self,
        script_data: dict,
        output_dir: str,
        resolution: tuple[int, int] = (1080, 1920),
        fps: int = 30,
        template_id: str = "default",
    ) -> EngineResult:
        blender_exe = get_blender_path()
        if not blender_exe:
            return EngineResult(success=False, output_path=output_dir, error="Blender not found")

        os.makedirs(output_dir, exist_ok=True)

        # Write script data to JSON for Blender to read
        data_path = os.path.join(output_dir, "anim_data.json")
        with open(data_path, "w", encoding="utf-8") as f:
            json.dump({
                "resolution": list(resolution),
                "fps": fps,
                "output_dir": output_dir.replace("\\", "/"),
                **script_data,
            }, f, ensure_ascii=False, indent=2)

        # Generate Blender Python script
        script_path = os.path.join(output_dir, "render_anim.py")
        # Use template if specified
        template_script = get_template_script(template_id) if template_id != "default" else ""
        scene_script = self._generate_scene_script(template_id)
        animation_script = self._generate_animation_script(data_path, output_dir, resolution, fps)
        script = template_script + scene_script + animation_script
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(script)

        try:
            result = subprocess.run(
                [blender_exe, "--background", "--python", script_path],
                capture_output=True,
                timeout=300,
                cwd=output_dir,
            )

            if result.returncode == 0:
                # Find rendered frames
                frames_dir = os.path.join(output_dir, "frames")
                if os.path.isdir(frames_dir):
                    frames = sorted([f for f in os.listdir(frames_dir) if f.endswith(".png")])
                    if frames:
                        return EngineResult(
                            success=True,
                            output_path=frames_dir,
                            metadata={"frame_count": len(frames), "first_frame": frames[0] if frames else None},
                        )

            stderr = result.stderr.decode("utf-8", errors="replace") if result.stderr else ""
            return EngineResult(success=False, output_path=output_dir, error=f"Blender render failed: {stderr[:500]}")

        except subprocess.TimeoutExpired:
            return EngineResult(success=False, output_path=output_dir, error="Blender render timeout")
        except Exception as e:
            return EngineResult(success=False, output_path=output_dir, error=str(e))

    def _generate_scene_script(self, template_id: str) -> str:
        if template_id in ("default", ""):
            return '''
# Default scene setup
bpy.ops.object.camera_add(location=(0, -5, 3))
camera = bpy.context.object
camera.rotation_euler = (math.radians(70), 0, 0)
bpy.context.scene.camera = camera

bpy.ops.object.light_add(type="SUN", location=(5, -5, 10))
sun = bpy.context.object
sun.data.energy = 3

bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 0, -0.1))
ground = bpy.context.object
ground.name = "Ground"

world = bpy.data.worlds.get("World")
if world is None:
    world = bpy.data.worlds.new("World")
bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.15, 0.15, 0.25, 1.0)
    bg.inputs[1].default_value = 0.8
'''
        # For template scenes, camera + basic setup
        return '''
bpy.ops.object.camera_add(location=(0, -5, 3))
camera = bpy.context.object
camera.rotation_euler = (math.radians(70), 0, 0)
bpy.context.scene.camera = camera
'''

    def _generate_animation_script(self, data_path: str, output_dir: str, resolution: tuple[int, int], fps: int) -> str:
        w, h = resolution
        return f'''
import bpy
import json
import os
import math

# Load animation data
with open(r"{data_path}", "r", encoding="utf-8") as f:
    data = json.load(f)

output_dir = r"{output_dir}"
w, h = {w}, {h}

# Clear existing scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# Set render settings
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = w
scene.render.resolution_y = h
scene.render.fps = {fps}
scene.render.image_settings.file_format = "PNG"
scene.frame_start = 1
scene.frame_end = data.get("duration_frames", 90)

# Output path
frames_dir = os.path.join(output_dir, "frames")
os.makedirs(frames_dir, exist_ok=True)
scene.render.filepath = os.path.join(frames_dir, "frame_####.png")

# Add camera
bpy.ops.object.camera_add(location=(0, -5, 3))
camera = bpy.context.object
camera.rotation_euler = (math.radians(70), 0, 0)
scene.camera = camera

# Add light
bpy.ops.object.light_add(type="SUN", location=(5, -5, 10))
sun = bpy.context.object
sun.data.energy = 3

# Create animation based on script data
subject = data.get("subject", "character")
action = data.get("action", "idle")
style = data.get("style", "simple")

if style == "3d" or True:
    # Add a simple character (UV sphere body + cube head)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.4, location=(0, 0, 0.4))
    body = bpy.context.object
    body.name = "Body"
    
    bpy.ops.mesh.primitive_cube_add(size=0.35, location=(0, 0, 1.0))
    head = bpy.context.object
    head.name = "Head"
    
    # Simple bounce animation
    if "jump" in action.lower() or "bounce" in action.lower() or "跳" in action:
        body.location.z = 0.4
        head.location.z = 1.0
        body.keyframe_insert(data_path="location", index=2, frame=1)
        head.keyframe_insert(data_path="location", index=2, frame=1)
        
        body.location.z = 1.5
        head.location.z = 2.1
        body.keyframe_insert(data_path="location", index=2, frame=15)
        head.keyframe_insert(data_path="location", index=2, frame=15)
        
        body.location.z = 0.4
        head.location.z = 1.0
        body.keyframe_insert(data_path="location", index=2, frame=30)
        head.keyframe_insert(data_path="location", index=2, frame=30)
        
        body.location.z = 1.5
        head.location.z = 2.1
        body.keyframe_insert(data_path="location", index=2, frame=45)
        head.keyframe_insert(data_path="location", index=2, frame=45)
        
        body.location.z = 0.4
        head.location.z = 1.0
        body.keyframe_insert(data_path="location", index=2, frame=60)
        head.keyframe_insert(data_path="location", index=2, frame=60)

    elif "rotate" in action.lower() or "回転" in action:
        body.rotation_euler = (0, 0, 0)
        body.keyframe_insert(data_path="rotation_euler", index=2, frame=1)
        head.rotation_euler = (0, 0, 0)
        head.keyframe_insert(data_path="rotation_euler", index=2, frame=1)
        body.rotation_euler = (0, 0, math.radians(360))
        body.keyframe_insert(data_path="rotation_euler", index=2, frame=60)
        head.rotation_euler = (0, 0, math.radians(360))
        head.keyframe_insert(data_path="rotation_euler", index=2, frame=60)
    
    elif "wave" in action.lower() or "手を振" in action:
        bpy.ops.mesh.primitive_cube_add(size=0.12, location=(0.55, 0, 1.0))
        arm = bpy.context.object
        arm.name = "Arm"
        arm.rotation_euler = (0, 0, 0)
        arm.keyframe_insert(data_path="rotation_euler", index=2, frame=1)
        arm.rotation_euler = (0, 0, math.radians(30))
        arm.keyframe_insert(data_path="rotation_euler", index=2, frame=15)
        arm.rotation_euler = (0, 0, math.radians(-30))
        arm.keyframe_insert(data_path="rotation_euler", index=2, frame=30)
        arm.rotation_euler = (0, 0, 0)
        arm.keyframe_insert(data_path="rotation_euler", index=2, frame=45)
    
    else:
        # Idle: gentle hover
        body.location.z = 0.4
        body.keyframe_insert(data_path="location", index=2, frame=1)
        body.location.z = 0.5
        body.keyframe_insert(data_path="location", index=2, frame=30)
        body.location.z = 0.4
        body.keyframe_insert(data_path="location", index=2, frame=60)
        head.location.z = 1.0
        head.keyframe_insert(data_path="location", index=2, frame=1)
        head.location.z = 1.1
        head.keyframe_insert(data_path="location", index=2, frame=30)
        head.location.z = 1.0
        head.keyframe_insert(data_path="location", index=2, frame=60)

# Add ground plane
bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 0, -0.1))
ground = bpy.context.object
ground.name = "Ground"

# Set world color
world = bpy.data.worlds.get("World")
if world is None:
    world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.15, 0.15, 0.25, 1.0)
    bg.inputs[1].default_value = 0.8

# Render animation
bpy.ops.render.render(animation=True, write_still=True)

print("BLENDER_RENDER_COMPLETE")
'''
