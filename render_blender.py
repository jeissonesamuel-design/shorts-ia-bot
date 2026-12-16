import os
import sys
import json
import math
import bpy

argv = sys.argv
argv = argv[argv.index("--") + 1:]
config_path = argv[0]

with open(config_path, "r", encoding="utf-8") as f:
    cfg = json.load(f)


def limpiar_escena():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def crear_material(nombre, color_rgba, emission=0.0, roughness=0.6):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = color_rgba
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission
        elif "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = color_rgba
    return mat


def add_box(name, loc, scale, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_cylinder(name, loc, radius, depth, mat, rot=(0, 0, 0), vertices=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    if mat:
        obj.data.materials.append(mat)
    return obj


def add_sphere(name, loc, radius, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    if mat:
        obj.data.materials.append(mat)
    return obj


def configurar_iluminacion_y_cielo(momento_dia):
    world = bpy.data.worlds.new("Mundo3D")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")

    bpy.ops.object.light_add(type="SUN", location=(6, -8, 14))
    sol = bpy.context.active_object
    sol.data.use_shadow = True

    if momento_dia == "noche":
        if bg:
            bg.inputs[0].default_value = (0.015, 0.028, 0.065, 1.0)
            bg.inputs[1].default_value = 0.7
        sol.data.energy = 1.2
        sol.data.color = (0.55, 0.70, 1.0)
        sol.rotation_euler = (math.radians(48), math.radians(15), math.radians(30))
        mat_luna = crear_material("Luna", (0.98, 0.95, 0.82, 1.0), emission=4.0)
        add_sphere("Luna3D", (7.5, 28.0, 14.0), 2.1, mat_luna)
    elif momento_dia == "atardecer":
        if bg:
            bg.inputs[0].default_value = (0.28, 0.11, 0.14, 1.0)
            bg.inputs[1].default_value = 1.0
        sol.data.energy = 3.2
        sol.data.color = (1.0, 0.52, 0.28)
        sol.rotation_euler = (math.radians(72), math.radians(10), math.radians(-25))
        mat_sol = crear_material("SolAtardecer", (1.0, 0.45, 0.18, 1.0), emission=5.0)
        add_sphere("Sol3D", (0.0, 32.0, 4.5), 3.4, mat_sol)
    else:
        if bg:
            bg.inputs[0].default_value = (0.16, 0.42, 0.85, 1.0)
            bg.inputs[1].default_value = 1.2
        sol.data.energy = 3.8
        sol.data.color = (1.0, 0.96, 0.88)
        sol.rotation_euler = (math.radians(42), math.radians(20), math.radians(35))
        mat_nube = crear_material("Nube", (0.96, 0.98, 1.0, 1.0), emission=0.25, roughness=0.9)
        for nx, ny, nz in [(-7.5, 22.0, 10.5), (-5.8, 22.5, 10.2), (6.5, 24.0, 11.5), (8.2, 24.3, 11.1)]:
            add_sphere("Nube", (nx, ny, nz), 1.8, mat_nube, scale=(1.6, 0.8, 0.65))


def construir_entorno_3d(entorno, momento_dia):
    luz_win_em = 3.2 if momento_dia in ("noche", "atardecer") else 0.4
    luz_win_col = (1.0, 0.82, 0.35, 1.0) if momento_dia in ("noche", "atardecer") else (0.55, 0.78, 0.95, 1.0)
    mat_ventana = crear_material("Ventana", luz_win_col, emission=luz_win_em, roughness=0.2)

    if entorno == "ciudad_avenida":
        mat_acera = crear_material("Acera", (0.42, 0.45, 0.50, 1.0), roughness=0.85)
        mat_asfalto = crear_material("Asfalto", (0.11, 0.12, 0.15, 1.0), roughness=0.9)
        mat_cebra = crear_material("Cebra", (0.92, 0.93, 0.95, 1.0), roughness=0.6)
        add_box("Acera3D", (0, 2.0, -0.25), (36.0, 14.0, 0.5), mat_acera)
        add_box("Asfalto3D", (0, -7.5, -0.35), (36.0, 7.0, 0.5), mat_asfalto)
        for cx in (-4.5, -2.2, 0.1, 2.4, 4.7):
            add_box("PasoPeatonal", (cx, -6.2, -0.09), (1.1, 3.2, 0.02), mat_cebra)

        edificios = [
            (-7.2, 11.0, 5.2, 4.5, 13.0, (0.14, 0.19, 0.28, 1.0)),
            (-1.8, 12.5, 5.0, 4.5, 16.5, (0.18, 0.24, 0.34, 1.0)),
            (3.6, 11.5, 4.8, 4.5, 14.0, (0.12, 0.17, 0.25, 1.0)),
            (8.6, 10.5, 5.2, 4.5, 12.0, (0.16, 0.22, 0.31, 1.0)),
        ]
        for idx_b, (bx, by, bw, bd, bh, col) in enumerate(edificios):
            mat_b = crear_material(f"Edificio_{idx_b}", col, roughness=0.75)
            add_box(f"Edif_{idx_b}", (bx, by, bh / 2.0), (bw, bd, bh), mat_b)
            y_front = by - bd / 2.0 - 0.03
            for wz in [1.8 + k * 1.45 for k in range(int((bh - 2.2) / 1.45))]:
                for wx in [bx - bw * 0.30, bx, bx + bw * 0.30]:
                    add_box("Win", (wx, y_front, wz), (0.68, 0.08, 0.85), mat_ventana)

        mat_poste = crear_material("Poste", (0.10, 0.12, 0.16, 1.0), roughness=0.4)
        mat_foco = crear_material("Foco", (1.0, 0.86, 0.45, 1.0), emission=6.0)
        for fx in (-4.4, 4.4):
            add_cylinder("FarolaPoste", (fx, 3.4, 2.4), 0.11, 4.8, mat_poste)
            add_sphere("FarolaFoco", (fx, 3.2, 4.85), 0.28, mat_foco)
            if momento_dia in ("noche", "atardecer"):
                bpy.ops.object.light_add(type="POINT", location=(fx, 2.8, 4.5))
                pt = bpy.context.active_object
                pt.data.energy = 260.0
                pt.data.color = (1.0, 0.82, 0.45)

    elif entorno == "mansion_lujo":
        mat_pasto = crear_material("Pasto", (0.16, 0.38, 0.20, 1.0), roughness=0.9)
        mat_camino = crear_material("CaminoPiedra", (0.76, 0.72, 0.66, 1.0), roughness=0.7)
        mat_muro = crear_material("MuroMansion", (0.92, 0.87, 0.80, 1.0), roughness=0.6)
        mat_techo = crear_material("TechoMansion", (0.45, 0.22, 0.12, 1.0), roughness=0.7)
        mat_puerta = crear_material("PuertaMadera", (0.30, 0.16, 0.08, 1.0), roughness=0.5)
        add_box("Jardin", (0, 2.0, -0.25), (36.0, 24.0, 0.5), mat_pasto)
        add_box("Entrada", (0, 1.5, -0.08), (3.8, 14.0, 0.18), mat_camino)
        add_box("MansionCuerpo", (0, 11.0, 4.2), (13.5, 5.5, 8.4), mat_muro)
        add_box("MansionTecho", (0, 11.0, 8.9), (14.4, 6.2, 1.2), mat_techo)
        add_box("PuertaPrincipal", (0, 8.2, 1.9), (2.0, 0.25, 3.8), mat_puerta)
        for cx in (-4.8, -2.5, 2.5, 4.8):
            add_cylinder("ColumnaMansion", (cx, 8.0, 4.2), 0.34, 8.4, mat_muro)
        for wx in (-3.6, 3.6):
            add_box("VentanaMansion", (wx, 8.22, 5.4), (1.3, 0.15, 1.9), mat_ventana)

    elif entorno == "mar_dividido":
        mat_arena = crear_material("Arena", (0.76, 0.58, 0.36, 1.0), roughness=0.9)
        mat_agua = crear_material("AguaMuro", (0.03, 0.42, 0.72, 1.0), roughness=0.25)
        mat_espuma = crear_material("Espuma", (0.75, 0.92, 0.98, 1.0), emission=0.4)
        add_box("FondoMar", (0, 4.0, -0.25), (36.0, 30.0, 0.5), mat_arena)
        add_box("MuroAguaIzq", (-8.5, 6.0, 4.2), (11.0, 26.0, 8.4), mat_agua)
        add_box("MuroAguaDer", (8.5, 6.0, 4.2), (11.0, 26.0, 8.4), mat_agua)
        add_box("CrestaIzq", (-3.1, 6.0, 8.4), (0.4, 26.0, 0.4), mat_espuma)
        add_box("CrestaDer", (3.1, 6.0, 8.4), (0.4, 26.0, 0.4), mat_espuma)

    elif entorno in ("oficina_moderna", "laboratorio_ciencia"):
        mat_piso = crear_material("PisoInterior", (0.22, 0.24, 0.30, 1.0), roughness=0.4)
        mat_pared = crear_material("ParedInterior", (0.16, 0.18, 0.24, 1.0), roughness=0.7)
        mat_mesa = crear_material("Escritorio3D", (0.48, 0.36, 0.26, 1.0), roughness=0.5)
        add_box("Piso", (0, 2.0, -0.25), (24.0, 20.0, 0.5), mat_piso)
        add_box("ParedIzq", (-7.5, 5.0, 4.5), (0.5, 16.0, 9.0), mat_pared)
        add_box("ParedDer", (7.5, 5.0, 4.5), (0.5, 16.0, 9.0), mat_pared)
        add_box("ParedFondoBajo", (0, 10.5, 1.4), (15.5, 0.5, 2.8), mat_pared)
        add_box("Escritorio", (0, 4.6, 0.75), (4.6, 1.5, 0.16), mat_mesa)
        add_box("Pata1", (-2.0, 4.6, 0.37), (0.18, 1.2, 0.74), mat_pared)
        add_box("Pata2", (2.0, 4.6, 0.37), (0.18, 1.2, 0.74), mat_pared)

    elif entorno == "espacio_planeta":
        mat_suelo_lunar = crear_material("SueloPlaneta", (0.24, 0.25, 0.33, 1.0), roughness=0.95)
        mat_planeta = crear_material("PlanetaGigante", (0.88, 0.38, 0.22, 1.0), emission=0.35)
        mat_anillo = crear_material("AnilloPlaneta", (0.95, 0.72, 0.45, 1.0), emission=0.3)
        add_sphere("SuperficiePlaneta", (0, 2.0, -14.0), 14.0, mat_suelo_lunar)
        add_sphere("PlanetaFondo", (4.5, 28.0, 11.5), 4.2, mat_planeta)
        add_cylinder("Anillo", (4.5, 28.0, 11.5), 6.8, 0.08, mat_anillo, rot=(math.radians(72), math.radians(18), 0), vertices=48)

    else:
        mat_tierra = crear_material("Tierra", (0.22, 0.32, 0.22, 1.0) if entorno == "bosque_misterioso" else (0.72, 0.56, 0.34, 1.0), roughness=0.9)
        add_box("Terreno3D", (0, 3.0, -0.25), (38.0, 28.0, 0.5), mat_tierra)
        if entorno == "bosque_misterioso":
            mat_tronco = crear_material("Tronco", (0.26, 0.17, 0.10, 1.0))
            mat_copa = crear_material("CopaArbol", (0.10, 0.32, 0.16, 1.0))
            for tx, ty in [(-5.5, 6.5), (-3.2, 9.5), (3.4, 8.8), (5.8, 6.2), (-6.8, 11.0), (6.5, 11.5)]:
                add_cylinder("Tronco", (tx, ty, 2.4), 0.32, 4.8, mat_tronco)
                add_sphere("Copa", (tx, ty, 5.2), 1.85, mat_copa)
        else:
            mat_piedra = crear_material("PiedraTemplo", (0.78, 0.70, 0.58, 1.0))
            for cx in (-4.8, -2.2, 2.2, 4.8):
                add_cylinder("ColumnaTemplo", (cx, 8.5, 3.8), 0.42, 7.6, mat_piedra)
                add_box("Capitel", (cx, 8.5, 7.7), (1.15, 1.15, 0.4), mat_piedra)


def crear_plano_personaje_2d(idx_card, secuencia_png, x_norm, y_suelo_norm, escala_actor):
    world_x = (x_norm - 0.5) * 6.4
    world_y = 1.2 + (y_suelo_norm - 0.76) * 8.0
    alto_3d = 3.25 * escala_actor
    ancho_3d = alto_3d * (900.0 / 1100.0)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(world_x, world_y, alto_3d / 2.0), rotation=(math.radians(90), 0, 0))
    plano = bpy.context.active_object
    plano.name = f"Actor2D_Card_{idx_card}"
    plano.scale = (ancho_3d, alto_3d, 1.0)

    mat = bpy.data.materials.new(name=f"MatActor2D_{idx_card}")
    mat.use_nodes = True
    if hasattr(mat, "blend_method"):
        mat.blend_method = "CLIP"
    if hasattr(mat, "shadow_method"):
        mat.shadow_method = "CLIP"

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.85
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.05

    tex_node = nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(secuencia_png)
    img.source = "SEQUENCE"
    tex_node.image = img
    tex_node.image_user.frame_duration = cfg["total_frames"]
    tex_node.image_user.frame_start = 1
    tex_node.image_user.frame_offset = 0
    tex_node.image_user.use_auto_refresh = True

    links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
    plano.data.materials.append(mat)
    return plano


def configurar_camara_3d(movimiento, total_frames):
    bpy.ops.object.camera_add(location=(0.0, -7.2, 2.35), rotation=(math.radians(84), 0.0, 0.0))
    cam = bpy.context.active_object
    cam.data.lens = 34.0
    bpy.context.scene.camera = cam

    if movimiento == "zoom_punch":
        cam.location = (0.0, -8.4, 2.55)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0.0, -5.8, 2.15)
        cam.keyframe_insert(data_path="location", frame=min(12, total_frames))
        cam.location = (0.18, -5.4, 2.10)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    elif movimiento == "zoom_out":
        cam.location = (0.0, -5.5, 2.10)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0.0, -8.2, 2.60)
        cam.keyframe_insert(data_path="location", frame=total_frames)
    elif movimiento == "pan_izq":
        cam.location = (1.35, -6.8, 2.30)
        cam.rotation_euler = (math.radians(84), 0.0, math.radians(7))
        cam.keyframe_insert(data_path="location", frame=1)
        cam.keyframe_insert(data_path="rotation_euler", frame=1)
        cam.location = (-1.35, -6.8, 2.30)
        cam.rotation_euler = (math.radians(84), 0.0, math.radians(-7))
        cam.keyframe_insert(data_path="location", frame=total_frames)
        cam.keyframe_insert(data_path="rotation_euler", frame=total_frames)
    elif movimiento == "pan_der":
        cam.location = (-1.35, -6.8, 2.30)
        cam.rotation_euler = (math.radians(84), 0.0, math.radians(-7))
        cam.keyframe_insert(data_path="location", frame=1)
        cam.keyframe_insert(data_path="rotation_euler", frame=1)
        cam.location = (1.35, -6.8, 2.30)
        cam.rotation_euler = (math.radians(84), 0.0, math.radians(7))
        cam.keyframe_insert(data_path="location", frame=total_frames)
        cam.keyframe_insert(data_path="rotation_euler", frame=total_frames)
    else:
        cam.location = (0.0, -7.8, 2.45)
        cam.keyframe_insert(data_path="location", frame=1)
        cam.location = (0.0, -5.7, 2.12)
        cam.keyframe_insert(data_path="location", frame=total_frames)


def main():
    limpiar_escena()
    scene = bpy.context.scene

    # Detectar motor compatible (Blender 4.x usa BLENDER_EEVEE_NEXT, 3.x usa BLENDER_EEVEE)
    motores_disponibles = [item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items]
    if "BLENDER_EEVEE_NEXT" in motores_disponibles:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
        if hasattr(scene, "eevee"):
            scene.eevee.taa_render_samples = 8
    elif "BLENDER_EEVEE" in motores_disponibles:
        scene.render.engine = "BLENDER_EEVEE"
        if hasattr(scene, "eevee"):
            scene.eevee.taa_render_samples = 8
    else:
        scene.render.engine = "BLENDER_WORKBENCH"

    os.makedirs(cfg["out_dir"], exist_ok=True)
    scene.render.resolution_x = cfg["w"]
    scene.render.resolution_y = cfg["h"]
    scene.render.resolution_percentage = 100
    scene.render.fps = cfg["fps"]
    scene.frame_start = 1
    scene.frame_end = cfg["total_frames"]
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = os.path.join(cfg["out_dir"], "b_")

    configurar_iluminacion_y_cielo(cfg["momento_dia"])
    construir_entorno_3d(cfg["entorno"], cfg["momento_dia"])

    for i_c, actor_cfg in enumerate(cfg["actores_cards"]):
        crear_plano_personaje_2d(
            i_c,
            actor_cfg["seq_first_png"],
            actor_cfg["x"],
            actor_cfg["y_suelo"],
            actor_cfg["escala"]
        )

    configurar_camara_3d(cfg["movimiento_camara"], cfg["total_frames"])
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
