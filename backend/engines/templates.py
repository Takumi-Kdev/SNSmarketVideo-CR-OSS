import os
import json
from pathlib import Path

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "assets" / "blender_templates"
USER_TEMPLATES_DIR = TEMPLATES_DIR / "user"

TEMPLATES = {
    "room": {
        "name": "部屋",
        "description": "室内の部屋シーン（床・壁・机・ライト付き）",
        "icon": "🏠",
    },
    "outdoor": {
        "name": "屋外",
        "description": "屋外の草原シーン（地面・空・木・太陽光付き）",
        "icon": "🌳",
    },
    "studio": {
        "name": "スタジオ",
        "description": "撮影スタジオ風（無地背景・3点ライティング）",
        "icon": "🎬",
    },
    "space": {
        "name": "宇宙",
        "description": "宇宙空間（星・暗黒・惑星オブジェクト）",
        "icon": "🚀",
    },
    "underwater": {
        "name": "水中",
        "description": "水中シーン（青い光・泡・海底）",
        "icon": "🌊",
    },
    "abstract": {
        "name": "アブストラクト",
        "description": "幾何学的な抽象空間（光る輪・パーティクル）",
        "icon": "🎨",
    },
}


def list_templates() -> list[dict]:
    result = []
    for tid, t in TEMPLATES.items():
        result.append({"id": tid, **t})
    # Scan user templates
    if USER_TEMPLATES_DIR.exists():
        for f in USER_TEMPLATES_DIR.glob("*.json"):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    data = json.load(fp)
                data["id"] = f.stem
                if "name" not in data:
                    data["name"] = f.stem
                result.append(data)
            except Exception:
                pass
    return result


def get_template_script(template_id: str) -> str:
    """Generate Blender Python script for the given template scene setup."""
    base = _get_base_scene_setup()

    templates_scripts = {
        "room": _room_template(),
        "outdoor": _outdoor_template(),
        "studio": _studio_template(),
        "space": _space_template(),
        "underwater": _underwater_template(),
        "abstract": _abstract_template(),
    }

    if template_id in templates_scripts:
        return base + templates_scripts[template_id]

    # Try user template
    user_file = USER_TEMPLATES_DIR / f"{template_id}.json"
    if user_file.exists():
        try:
            with open(user_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return base + data.get("blender_script", _default_template())
        except Exception:
            pass

    return base + _default_template()


def _get_base_scene_setup() -> str:
    return '''
import bpy
import math
import random

# Clear scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
'''

def _default_template() -> str:
    return '''
# Default ground plane
bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 0, -0.1))
'''

def _room_template() -> str:
    return '''
# Room: floor, walls, desk, light
bpy.ops.mesh.primitive_plane_add(size=8, location=(0, 0, 0))
floor = bpy.context.object
floor.name = "Floor"

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -3, 2))
wall = bpy.context.object
wall.name = "Wall_Back"
wall.scale = (6, 0.2, 4)

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1, 0.8))
desk = bpy.context.object
desk.name = "Desk"
desk.scale = (2, 1.5, 0.1)

bpy.ops.object.light_add(type="AREA", location=(0, -2, 3))
light = bpy.context.object
light.data.energy = 200
light.data.size = 2

bpy.ops.object.light_add(type="POINT", location=(3, 2, 2))
light2 = bpy.context.object
light2.data.energy = 80
light2.data.color = (1.0, 0.95, 0.8)

bpy.context.scene.world.use_nodes = True
bg = bpy.context.scene.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.12, 0.10, 0.08, 1.0)
    bg.inputs[1].default_value = 0.3
'''

def _outdoor_template() -> str:
    return '''
# Outdoor: ground, sky, trees, sun
bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, -0.1))
ground = bpy.context.object
ground.name = "Ground"

bpy.ops.object.light_add(type="SUN", location=(5, -5, 10))
sun = bpy.context.object
sun.data.energy = 5
sun.data.angle = math.radians(5)

for i in range(3):
    x = random.uniform(-4, 4)
    y = random.uniform(-4, 0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=2, location=(x, y, 1))
    tree = bpy.context.object
    tree.name = f"Tree_{i}"
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6, location=(x, y, 2.3))
    canopy = bpy.context.object
    canopy.name = f"Canopy_{i}"

bpy.context.scene.world.use_nodes = True
bg = bpy.context.scene.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.3, 0.5, 0.8, 1.0)
    bg.inputs[1].default_value = 1.5
'''

def _studio_template() -> str:
    return '''
# Studio: plain backdrop, 3-point lighting
bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, -0.2))
floor = bpy.context.object
floor.name = "Floor"

bpy.ops.mesh.primitive_plane_add(size=8, location=(0, -3, 4))
backdrop = bpy.context.object
backdrop.name = "Backdrop"
backdrop.rotation_euler = (math.radians(90), 0, 0)

bpy.ops.object.light_add(type="AREA", location=(0, -2, 3))
key = bpy.context.object
key.data.energy = 300
key.data.size = 1.5

bpy.ops.object.light_add(type="AREA", location=(-3, 1, 2))
fill = bpy.context.object
fill.data.energy = 150
fill.data.size = 2

bpy.ops.object.light_add(type="AREA", location=(0, -4, 3))
rim = bpy.context.object
rim.data.energy = 200
rim.data.size = 1

bpy.context.scene.world.use_nodes = True
bg = bpy.context.scene.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.05, 0.05, 0.05, 1.0)
'''

def _space_template() -> str:
    return '''
# Space: stars, dark void, planet
for i in range(50):
    x = random.uniform(-8, 8)
    y = random.uniform(-8, 8)
    z = random.uniform(1, 6)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=(x, y, z))
    star = bpy.context.object
    star.name = f"Star_{i}"

bpy.ops.mesh.primitive_uv_sphere_add(radius=1.5, location=(0, -5, 3))
planet = bpy.context.object
planet.name = "Planet"

bpy.ops.object.light_add(type="SUN", location=(10, 5, 8))
sun = bpy.context.object
sun.data.energy = 8
sun.data.color = (0.8, 0.9, 1.0)

bpy.context.scene.world.use_nodes = True
bg = bpy.context.scene.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.01, 0.01, 0.05, 1.0)
'''

def _underwater_template() -> str:
    return '''
# Underwater: blue fog, bubbles, seabed
bpy.ops.mesh.primitive_plane_add(size=15, location=(0, 0, -1))
seabed = bpy.context.object
seabed.name = "Seabed"

for i in range(20):
    x = random.uniform(-5, 5)
    y = random.uniform(-5, 5)
    z = random.uniform(0, 5)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.08, location=(x, y, z))
    bubble = bpy.context.object
    bubble.name = f"Bubble_{i}"

bpy.ops.object.light_add(type="AREA", location=(0, -2, 4))
light = bpy.context.object
light.data.energy = 500
light.data.color = (0.3, 0.5, 1.0)

bpy.context.scene.world.use_nodes = True
bg = bpy.context.scene.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.02, 0.08, 0.15, 1.0)
    bg.inputs[1].default_value = 0.5

scene.eevee.use_volumetric_lights = True
'''

def _abstract_template() -> str:
    return '''
# Abstract: geometric shapes, rings, particles
for i in range(5):
    angle = i * math.radians(72)
    r = 2.5
    x = r * math.cos(angle)
    y = r * math.sin(angle)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.6, minor_radius=0.08, location=(x, y, 2))
    ring = bpy.context.object
    ring.name = f"Ring_{i}"

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=0.4, location=(0, 0, 2))
core = bpy.context.object
core.name = "Core"

bpy.ops.object.light_add(type="POINT", location=(0, 0, 3))
light = bpy.context.object
light.data.energy = 500
light.data.color = (1.0, 0.5, 1.0)

bpy.context.scene.world.use_nodes = True
bg = bpy.context.scene.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.02, 0.01, 0.03, 1.0)
'''
