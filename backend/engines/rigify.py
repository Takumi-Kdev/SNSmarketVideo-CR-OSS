import os
from .base import EngineResult
from ..tools import get_blender_path


class RigifyEngine:
    """Character animation engine using Blender's Rigify addon."""

    CHARACTERS = {
        "human": {"name": "人間", "height": 1.8, "icon": "🧑"},
        "cat": {"name": "猫", "height": 0.4, "icon": "🐱"},
        "robot": {"name": "ロボット", "height": 1.5, "icon": "🤖"},
    }

    MOTIONS = {
        "walk": {"name": "歩く", "frames": 60, "icon": "🚶"},
        "run": {"name": "走る", "frames": 40, "icon": "🏃"},
        "jump": {"name": "ジャンプ", "frames": 45, "icon": "🦘"},
        "wave": {"name": "手を振る", "frames": 50, "icon": "👋"},
        "dance": {"name": "踊る", "frames": 90, "icon": "💃"},
        "idle": {"name": "待機", "frames": 60, "icon": "🧍"},
    }

    def is_available(self) -> bool:
        return get_blender_path() is not None

    async def generate(
        self,
        character: str,
        motion: str,
        output_dir: str,
        resolution: tuple[int, int] = (1080, 1920),
        fps: int = 30,
        template_id: str = "studio",
    ) -> EngineResult:
        blender_exe = get_blender_path()
        if not blender_exe:
            return EngineResult(success=False, output_path=output_dir, error="Blender not found")

        os.makedirs(output_dir, exist_ok=True)
        from .templates import get_template_script

        # Build the full Blender script
        template_script = get_template_script(template_id) if template_id != "default" else ""
        rigify_script = self._build_rigify_script(character, motion, resolution, fps, output_dir)
        full_script = template_script + rigify_script

        script_path = os.path.join(output_dir, "rigify_render.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(full_script)

        import subprocess
        try:
            result = subprocess.run(
                [blender_exe, "--background", "--python", script_path],
                capture_output=True, timeout=300,
                cwd=output_dir,
            )

            frames_dir = os.path.join(output_dir, "frames")
            if result.returncode == 0 and os.path.isdir(frames_dir):
                frames = sorted([f for f in os.listdir(frames_dir) if f.endswith(".png")])
                if frames:
                    return EngineResult(
                        success=True,
                        output_path=frames_dir,
                        metadata={"frame_count": len(frames)},
                    )

            stderr = result.stderr.decode("utf-8", errors="replace") if result.stderr else ""
            return EngineResult(success=False, output_path=output_dir, error=f"Rigify render failed: {stderr[:500]}")

        except subprocess.TimeoutExpired:
            return EngineResult(success=False, output_path=output_dir, error="Rigify render timeout")
        except Exception as e:
            return EngineResult(success=False, output_path=output_dir, error=str(e))

    def _build_rigify_script(self, character: str, motion: str, resolution: tuple[int, int], fps: int, output_dir: str) -> str:
        w, h = resolution
        frames = self.MOTIONS.get(motion, self.MOTIONS["idle"])["frames"]

        return f'''
import bpy
import math
import os

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = {w}
scene.render.resolution_y = {h}
scene.render.fps = {fps}
scene.render.image_settings.file_format = "PNG"
scene.frame_start = 1
scene.frame_end = {frames}

frames_dir = os.path.join(r"{output_dir}", "frames")
os.makedirs(frames_dir, exist_ok=True)
scene.render.filepath = os.path.join(frames_dir, "frame_####.png")

bpy.ops.object.camera_add(location=(0, -5, 3))
camera = bpy.context.object
camera.rotation_euler = (math.radians(70), 0, 0)
scene.camera = camera

# Character model based on type
char = "{character}"
if char == "human":
    # Body
    bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, 1.0))
    body = bpy.context.object
    body.name = "Body"
    body.scale = (0.6, 0.4, 1.2)
    
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.28, location=(0, 0, 1.85))
    head = bpy.context.object
    head.name = "Head"
    
    # Arms
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0.45, 0, 1.3))
    l_arm = bpy.context.object
    l_arm.name = "L_Arm"
    l_arm.scale = (0.15, 0.15, 0.6)
    
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(-0.45, 0, 1.3))
    r_arm = bpy.context.object
    r_arm.name = "R_Arm"
    r_arm.scale = (0.15, 0.15, 0.6)
    
    # Legs
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0.15, 0, 0.25))
    l_leg = bpy.context.object
    l_leg.name = "L_Leg"
    l_leg.scale = (0.15, 0.15, 0.5)
    
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(-0.15, 0, 0.25))
    r_leg = bpy.context.object
    r_leg.name = "R_Leg"
    r_leg.scale = (0.15, 0.15, 0.5)

elif char == "cat":
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35, location=(0, 0, 0.5))
    body = bpy.context.object
    body.name = "Body"
    body.scale = (1.0, 0.7, 0.7)
    
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, location=(0, 0.4, 0.65))
    head = bpy.context.object
    head.name = "Head"
    
    # Ears
    bpy.ops.mesh.primitive_cone_add(radius1=0.08, radius2=0.02, depth=0.2, location=(0.12, 0.4, 0.9))
    bpy.ops.mesh.primitive_cone_add(radius1=0.08, radius2=0.02, depth=0.2, location=(-0.12, 0.4, 0.9))
    
    bpy.ops.mesh.primitive_cube_add(size=0.2, location=(0, 0.5, 0.35))
    tail = bpy.context.object
    tail.name = "Tail"
    tail.scale = (0.05, 0.05, 0.4)

elif char == "robot":
    bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, 1.0))
    body = bpy.context.object
    body.name = "Body"
    body.scale = (0.7, 0.5, 1.0)
    
    bpy.ops.mesh.primitive_cube_add(size=0.35, location=(0, 0, 1.15))
    head = bpy.context.object
    head.name = "Head"
    head.scale = (0.8, 0.6, 0.6)
    
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=(0.1, 0.15, 1.2))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=(-0.1, 0.15, 1.2))

# Ground plane
bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 0, -0.15))
ground = bpy.context.object
ground.name = "Ground"

# Motion animation
motion_type = "{motion}"
if motion_type == "walk":
    target = bpy.data.objects.get("Body")
    if target:
        target.location = (0, 0, 1.0)
        target.keyframe_insert(data_path="location", frame=1)
        target.location = (2, 0, 1.05)
        target.keyframe_insert(data_path="location", index=2, frame=15)
        target.keyframe_insert(data_path="location", frame=15)
        target.location = (4, 0, 1.0)
        target.keyframe_insert(data_path="location", index=2, frame=30)
        target.keyframe_insert(data_path="location", frame=30)
        target.location = (6, 0, 1.05)
        target.keyframe_insert(data_path="location", index=2, frame=45)
        target.keyframe_insert(data_path="location", frame=45)
        target.location = (8, 0, 1.0)
        target.keyframe_insert(data_path="location", index=2, frame=60)
        target.keyframe_insert(data_path="location", frame=60)

elif motion_type == "run":
    target = bpy.data.objects.get("Body")
    if target:
        target.location = (0, 0, 1.0)
        target.keyframe_insert(data_path="location", frame=1)
        target.location = (3, 0, 1.2)
        target.keyframe_insert(data_path="location", index=2, frame=10)
        target.keyframe_insert(data_path="location", frame=10)
        target.location = (6, 0, 1.0)
        target.keyframe_insert(data_path="location", index=2, frame=20)
        target.keyframe_insert(data_path="location", frame=20)
        target.location = (9, 0, 1.2)
        target.keyframe_insert(data_path="location", index=2, frame=30)
        target.keyframe_insert(data_path="location", frame=30)

elif motion_type == "dance":
    target = bpy.data.objects.get("Body")
    if target:
        target.rotation_euler = (0, 0, 0)
        target.keyframe_insert(data_path="rotation_euler", frame=1)
        target.rotation_euler = (0, 0, math.radians(30))
        target.keyframe_insert(data_path="rotation_euler", index=2, frame=22)
        target.rotation_euler = (0, 0, math.radians(-30))
        target.keyframe_insert(data_path="rotation_euler", index=2, frame=45)
        target.rotation_euler = (0, 0, 0)
        target.keyframe_insert(data_path="rotation_euler", index=2, frame=67)
        target.rotation_euler = (0, 0, math.radians(360))
        target.keyframe_insert(data_path="rotation_euler", index=2, frame=90)

elif motion_type == "jump":
    target = bpy.data.objects.get("Body")
    if target:
        target.location = (0, 0, 1.0)
        target.keyframe_insert(data_path="location", frame=1)
        target.location = (0, 0, 1.0)
        target.keyframe_insert(data_path="location", index=2, frame=10)
        target.location = (0, 0, 2.5)
        target.keyframe_insert(data_path="location", index=2, frame=22)
        target.location = (0, 0, 1.0)
        target.keyframe_insert(data_path="location", index=2, frame=35)

# Render
bpy.ops.render.render(animation=True, write_still=True)
print("RIGIFY_RENDER_COMPLETE")
'''
