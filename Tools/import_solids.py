"""Imports the solid shapes from build_solids.py and builds the materials that take real light.

Run inside the editor, headless, like import_assets.py:
UnrealEditor-Cmd <project> -EnablePlugins=PythonScriptPlugin -run=pythonscript -script="Tools/import_solids.py <art folder>/solid"
With M_Solid (or another material) instead of a folder, it only builds that material again.
With a folder named scenery, from build_scenery.py, it imports the trees and the mill.
"""
import os, sys
import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SOURCE = sys.argv[1]
ONLY = SOURCE if SOURCE.startswith("M_") else None
sys.argv[1] = "M_None"          # Loads the helpers of the other script without building anything.
import import_assets as base
from import_assets import F1, F3, EMISSIVE, OPACITY, OFFSET, LIB, MAT, TOOLS

base.ONLY = ONLY
PROP = unreal.MaterialProperty
DEST = "/Game/Solid"
HUE = """float3 g = pow(max(T, 0), 1 / 2.2);
float y = dot(g, float3(.299, .587, .114));
float2 iq = float2(dot(g, float3(.596, -.274, -.322)), dot(g, float3(.211, -.523, .312))) * Sa;
float s, c; sincos(radians(H), s, c);
iq = float2(iq.x * c - iq.y * s, iq.x * s + iq.y * c);
float3 p = pow(saturate(float3(y + .956 * iq.x + .621 * iq.y, y - .272 * iq.x - .647 * iq.y, y - 1.106 * iq.x + 1.703 * iq.y)), 2.2);
"""


def files():
    tasks = []
    for f in sorted(os.listdir(SOURCE)):
        t = unreal.AssetImportTask()
        t.filename, t.destination_path = os.path.join(SOURCE, f), DEST
        t.automated, t.replace_existing, t.save = True, True, False
        tasks.append(t)
    TOOLS.import_asset_tasks(tasks)
    for path in LIB.list_assets(DEST):
        a = unreal.load_asset(path)
        name = a.get_name()
        if isinstance(a, unreal.Texture2D):
            a.set_editor_property("never_stream", True)
            linear = name.startswith("n_") or name in ("cracks", "noise")
            a.set_editor_property("srgb", not linear)
            kinds = unreal.TextureCompressionSettings
            a.set_editor_property("compression_settings", kinds.TC_NORMALMAP if name.startswith("n_") else kinds.TC_VECTOR_DISPLACEMENTMAP if name == "noise" else kinds.TC_BC7)
            if name == "noise":
                a.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
            wrap = unreal.TextureAddress.TA_WRAP if name in ("cracks", "noise", "turf_meadow") else unreal.TextureAddress.TA_CLAMP
            a.set_editor_property("address_x", wrap)
            a.set_editor_property("address_y", wrap)
        elif isinstance(a, unreal.StaticMesh):
            box = a.get_bounding_box()
            if name[-1].isdigit():
                # A broken piece falls as a box, a little smaller than its shape so piles lie close.
                size, shape = box.max - box.min, unreal.KBoxElem()
                shape.set_editor_property("center", (box.max + box.min) / 2)
                for axis in "xyz":
                    shape.set_editor_property(axis, getattr(size, axis) * .9)
                body = a.get_editor_property("body_setup")
                geometry = body.get_editor_property("agg_geom")
                geometry.set_editor_property("box_elems", [shape])
                geometry.set_editor_property("convex_elems", [])
                body.set_editor_property("agg_geom", geometry)
            unreal.log(f"SOLID {name} {box.min} {box.max}")
    LIB.save_directory(DEST, False, True)


def lit(m, blend=unreal.BlendMode.BLEND_MASKED):
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("blend_mode", blend)


def solid(node, link, out, custom, m):
    """Painted art on a solid shape. The paint is the colour, and light, shadow, cracks and movement are real."""
    lit(m)
    m.set_editor_property("two_sided", False)
    number = lambda n, v, y: (node("ScalarParameter", -1300, y, parameter_name=n, default_value=v), "")
    tex = node("TextureSampleParameter2D", -900, 0, parameter_name="Tex", texture=unreal.load_asset("/Game/Art/bird_body"))
    normal = node("TextureSampleParameter2D", -900, 250, parameter_name="Normal", texture=unreal.load_asset(f"{DEST}/n_bird_body"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    tint = node("VectorParameter", -900, 500, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
    uv = (node("TextureCoordinate", -1600, 0), "")
    wide = number("Wide", 1, 600)
    split = custom("return U * float2(W, 1) * .9 + .13;", {"U": uv, "W": wide}, unreal.CustomMaterialOutputType.CMOT_FLOAT2, -1200, 700)
    crack = node("TextureSampleParameter2D", -900, 700, parameter_name="Cracks", texture=unreal.load_asset(f"{DEST}/cracks"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    link(split, "", crack, "UVs")
    paint = custom(HUE + """p = (abs(H) + abs(Sa - 1) < .001) ? T : p;
float open = max(smoothstep(.12, .3, Cr) * R, smoothstep(.45, .7, Cr) * G);
return p * C * lerp(1, .07, saturate(open)) * lerp(1, .8, Cr);""",
                   {"T": (tex, "RGB"), "C": (tint, ""), "H": number("Hue", 0, 800), "Sa": number("Sat", 1, 850), "Cr": number("Crack", 0, 900), "R": (crack, "R"), "G": (crack, "G")}, F3)
    out(paint, "", PROP.MP_BASE_COLOR)
    out(custom("""float b = dot(P, float3(.3, .6, .1));
float rim = pow(1 - saturate(dot(normalize(N), normalize(V))), 3);
return P * Fill + P * G * smoothstep(.25, .9, b) + F * float3(1.6, 1.5, 1.3) + P * rim * Rim;""",
               {"P": (paint, ""), "N": (node("PixelNormalWS", -900, 1000), ""), "V": (node("CameraVectorWS", -900, 1050), ""), "Fill": number("Fill", .1, 1100),
                "G": number("Glow", 0, 1150), "F": number("Flash", 0, 1200), "Rim": number("Rim", .5, 1250)}, F3, -300, 1000), "", EMISSIVE)
    out(normal, "RGB", PROP.MP_NORMAL)
    out(custom("return R;", {"R": number("Rough", .62, 1300)}, F1, -300, 500), "", PROP.MP_ROUGHNESS)
    out(custom("return .35;", {"R": number("Rough", .62, 1300)}, F1, -300, 600), "", PROP.MP_SPECULAR)
    out(custom("""float grain = frac(52.98 * frac(dot(floor(Parameters.SvPosition.xy) + 5.6 * View.StateFrameIndexMod8, float2(.0671, .00584))));
return max(A, Full) * step(grain, Fade);""", {"A": (tex, "A"), "Fade": (tint, "A"), "Full": number("Full", 0, 1350)}, F1, -300, 300), "", PROP.MP_OPACITY_MASK)
    # Plants bend from the root. Ears, arms and tufts, which lie far from the middle, swing after the body.
    out(custom("""float bend = (sin(T * 1.7 + P) + .4 * sin(T * 3.1 + P * 2)) * S * (1 - U.y);
float far = smoothstep(.16, .5, length(U - float2(.5, .56)));
float swing = sin(T * 4.3 + P + U.x * 5) * .6 + sin(T * 7.1 + P + U.y * 4) * .4;
return float3(bend + L.x * far, 0, swing * Lo * far + L.z * far);""",
               {"T": (node("Time", -900, 1400), ""), "S": number("Sway", 0, 1450), "U": uv, "P": number("Phase", 0, 1500), "Lo": number("Loose", 0, 1550),
                "L": (node("VectorParameter", -900, 1600, parameter_name="Lag", default_value=unreal.LinearColor(0, 0, 0, 0)), "")}, F3, -300, 1400), "", OFFSET)


def turf(node, link, out, custom, m):
    """The meadow running back into the distance, where it takes the colour of the air."""
    lit(m, unreal.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("two_sided", False)
    world = (node("WorldPosition", -1800, 0), "")
    looks = []
    for i, (size, turn) in enumerate(((760, ".97,.24"), (1730, ".62,.78"))):
        at = custom(f"float2 d = float2({turn}); return float2(dot(W.xy, d), dot(W.xy, float2(-d.y, d.x))) / {size};", {"W": world}, unreal.CustomMaterialOutputType.CMOT_FLOAT2, -1300, 250 * i)
        t = node("TextureSampleParameter2D", -900, 250 * i, parameter_name="Tex", texture=unreal.load_asset(f"{DEST}/turf_meadow"))
        link(at, "", t, "UVs")
        looks.append((t, "RGB"))
    tint = (node("VectorParameter", -900, 500, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1)), "")
    dust = (node("VectorParameter", -900, 600, parameter_name="Dust", default_value=unreal.LinearColor(1, 1, 1, 1)), "")
    out(custom("float far = smoothstep(-900, -4000, W.y); float wave = .5 + .5 * sin(W.x * .0021 + sin(W.y * .004) * 2);"
               "return lerp(lerp(A, B, .45) * lerp(1.25, 1.75, wave), D * float3(.30, .36, .30), far * .55) * C;", {"A": looks[0], "B": looks[1], "W": world, "C": tint, "D": dust}, F3), "", PROP.MP_BASE_COLOR)
    out(custom("return .9 + 0 * W.x;", {"W": world}, F1, -300, 300), "", PROP.MP_ROUGHNESS)
    out(custom("return .15 + 0 * W.x;", {"W": world}, F1, -300, 400), "", PROP.MP_SPECULAR)


def scenery(node, link, out, custom, m):
    """Trees, stones and grass. The corners carry the paint, and the distance takes the colour of the air."""
    lit(m, unreal.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("tangent_space_normal", False)
    number = lambda n, v, y: (node("ScalarParameter", -1300, y, parameter_name=n, default_value=v), "")
    colour = lambda n, y: (node("VectorParameter", -1300, y, parameter_name=n, default_value=unreal.LinearColor(1, 1, 1, 1)), "")
    paint, world, time = (node("VertexColor", -1300, 0), ""), (node("WorldPosition", -1300, 100), ""), (node("Time", -1300, 200), "")
    grain = (node("TextureObjectParameter", -1300, 700, parameter_name="Grain", texture=unreal.load_asset(f"{DEST}/noise"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR), "")
    body = custom("""float2 a = W.xz + W.y * .7;
float n = Texture2DSampleLevel(Grain, GrainSampler, a / 2100, 0).r * .6 + Texture2DSampleLevel(Grain, GrainSampler, a.yx / 610, 0).r * .4;
float run = Wet * smoothstep(.55, .75, Texture2DSampleLevel(Grain, GrainSampler, float2(a.x / 1500, a.y / 5200 + T * .16), 0).r);
float far = smoothstep(-900, -4200, W.y);
float3 c = pow(max(V, 0), 2.2) * lerp(.72, 1.3, n) * C + run * .5;
float3 air = lerp(D, float3(.62, .82, .95), .75);
return lerp(c * 1.45, air * float3(.42, .58, .60), far * .5);""", {"V": paint, "W": world, "T": time, "Grain": grain, "C": colour("Tint", 300), "D": colour("Dust", 400), "Wet": number("Wet", 0, 500)}, F3)
    out(body, "", PROP.MP_BASE_COLOR)
    out(custom("return pow(max(V, 0), 2.2) * G + B * F;", {"V": paint, "B": (body, ""), "G": number("Glow", 0, 600), "F": number("Fill", .06, 650)}, F3, -300, 200), "", EMISSIVE)
    out(custom("return R;", {"R": number("Rough", .8, 800)}, F1, -300, 500), "", PROP.MP_ROUGHNESS)
    out(custom("return .2 + .4 * Wet;", {"Wet": number("Wet", 0, 500)}, F1, -300, 600), "", PROP.MP_SPECULAR)
    # Both sides of a leaf take the light of the whole crown.
    out(custom("return N * S;", {"N": (node("VertexNormalWS", -900, 1000), ""), "S": (node("TwoSidedSign", -900, 1050), "")}, F3, -300, 700), "", PROP.MP_NORMAL)
    out(custom("""float gust = sin(T * 1.3 + W.x * .004 + W.y * .003) + .5 * sin(T * 3.1 + W.x * .013 + W.z * .01);
return float3(gust, gust * .3, .35 * sin(T * 2.3 + W.x * .02)) * S * saturate(W.z / 250 + .12);""", {"T": time, "W": world, "S": number("Sway", 0, 900)}, F3, -300, 900), "", OFFSET)
    for usage in (unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, unreal.MaterialUsage.MATUSAGE_NANITE):
        MAT.set_base_material_usage(m, usage, True)


def plant(folder):
    """Imports the shapes from build_scenery.py."""
    place = f"{DEST}/Scenery"
    tasks = []
    for f in sorted(os.listdir(folder)):
        t, ui = unreal.AssetImportTask(), unreal.FbxImportUI()
        for k, v in dict(import_mesh=True, import_materials=False, import_textures=False, import_as_skeletal=False, import_animations=False).items():
            ui.set_editor_property(k, v)
        ui.static_mesh_import_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
        ui.static_mesh_import_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        ui.static_mesh_import_data.set_editor_property("combine_meshes", True)
        ui.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
        t.filename, t.destination_path, t.options = os.path.join(folder, f), place, ui
        t.automated, t.replace_existing, t.save = True, True, False
        tasks.append(t)
    TOOLS.import_asset_tasks(tasks)
    looks = unreal.load_asset("/Game/Materials/M_Scenery")
    for path in LIB.list_assets(place):
        a = unreal.load_asset(path)
        if isinstance(a, unreal.StaticMesh):
            fine = a.get_editor_property("nanite_settings")
            fine.set_editor_property("enabled", True)
            fine.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.PRESERVE_AREA)  # Far crowns stay full.
            fine.set_editor_property("target_minimum_residency_in_kb", WHOLE)  # Otherwise the level opens with jagged trees while the detail loads.
            a.set_editor_property("nanite_settings", fine)
            slots = [str(s.material_slot_name) for s in a.static_materials]
            for i in range(len(slots)):
                a.set_material(i, looks)
            box = a.get_bounding_box()
            unreal.log(f"SOLID {a.get_name()} {slots} {box.min} {box.max}")
    LIB.save_directory(place, False, True)


def blaze(node, link, out, custom, m):
    """A ball of fire that cools into smoke, worked out in depth for every pixel."""
    data = {c: (node("PerInstanceCustomData", -900, 100 * i, data_index=i, const_default_value=float(i < 4)), "") for i, c in enumerate("RGBAFS")}
    grain = (node("TextureObjectParameter", -900, 700, parameter_name="Grain", texture=unreal.load_asset(f"{DEST}/noise"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR), "")
    smoke = custom("""struct FNoise
{
	float At(Texture2D Tex, SamplerState Smp, float3 x)
	{
		float3 i = floor(x), f = frac(x);
		f = f * f * (3 - 2 * f);
		float2 rg = Texture2DSampleLevel(Tex, Smp, (i.xy + float2(37, 17) * i.z + f.xy + .5) / 256, 0).rg;
		return lerp(rg.r, rg.g, f.z);
	}
	float Sum(Texture2D Tex, SamplerState Smp, float3 x)
	{
		return (At(Tex, Smp, x) * .5 + At(Tex, Smp, x * 2.1 + 7) * .27 + At(Tex, Smp, x * 4.3 + 3) * .15) / .92;
	}
} Noise;
float2 p = float2(U.x - .5, .5 - U.y) * 2;
float grow = 1 - pow(1 - saturate(F * 1.4), 4);
float size = lerp(.22, .74, grow), gone = smoothstep(.35, 1, F);
float3 fire = float3(R, G, B), sum = 0;
float left = 1;
const int Steps = 26;
float jitter = frac(sin(dot(U * 911, float2(12.99, 78.23))) * 43758.5);
for (int i = 0; i < Steps && left > .02; ++i)
{
	float3 q = float3(p, .95 - 1.9 * (i + jitter) / Steps);
	q.y -= gone * .16;
	float3 at = q * 2.9 / (.55 + .5 * grow) + float3(S * 71, S * 33 - F * 2.2, S * 57);
	float n = Noise.Sum(Grain, GrainSampler, at);
	float d = size * (.35 + 1.15 * n) - length(q) - gone * .42 * (1.25 - n);
	float thick = saturate(d * 13) * .55;
	if (thick <= 0) { continue; }
	float lit = Noise.At(Grain, GrainSampler, at + float3(-.35, .55, .5));
	float shade = saturate(.45 + (n - lit) * 1.6 + q.y * .55 - q.x * .25);
	float heat = saturate(.86 - F * 1.75 + (n - .5) * 4.6 - saturate(length(q) / size - .55) * .7);
	float3 smoky = lerp(float3(.035, .025, .035), float3(.36, .30, .30), shade * shade);
	float3 hot = lerp(fire * fire * .4, fire, smoothstep(.1, .8, heat)) + lerp(fire, float3(1, .6, .16), .5) * pow(heat, 5) * .6;
	sum += left * thick * lerp(smoky, hot, smoothstep(.03, .22, heat));
	left *= 1 - thick;
}
return float4(sum / max(1 - left, .001), (1 - left) * A);""",
                   {"U": (node("TextureCoordinate", -900, 800), ""), "Grain": grain, **data}, unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    for (r, g, b, a), kind, prop in (((True, True, True, False), F3, EMISSIVE), ((False, False, False, True), F1, OPACITY)):
        part = node("ComponentMask", -100, 0 if r else 300, r=r, g=g, b=b, a=a)
        link(smoke, "", part, "")
        out(part, "", prop)
    MAT.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)


def ribbon(node, link, out, custom, m):
    """The trail behind the bird: a bright core in a soft veil that frays towards its end."""
    c, uv = node("VertexColor", -900, 0), (node("TextureCoordinate", -900, 200), "")
    t = (node("Time", -900, 300), "")
    veil = custom("""float across = abs(U.y - .5) * 2;
float fray = .5 + .5 * sin(U.x * 9 - T * 11 + sin(U.y * 7 + U.x * 3) * 1.6);
float body = pow(saturate(1 - across), 1.6), core = pow(saturate(1 - across * 2.6), 2);
return saturate(body * lerp(.75, .35 + .65 * fray, 1 - A) + core) * A;""", {"U": uv, "T": t, "A": (c, "A")}, F1, -500, 200)
    out(custom("float core = pow(saturate(1 - abs(U.y - .5) * 5), 2); return C * (1 + core * 1.6 * A) + core * A * .35;", {"C": (c, ""), "U": uv, "A": (c, "A")}, F3), "", EMISSIVE)
    out(veil, "", OPACITY)


def sky():
    """A copy of the engine's soft sky, because the packaged game leaves the engine's own out."""
    if not unreal.EditorAssetLibrary.does_asset_exist(f"{DEST}/sky_ambient"):
        engine = unreal.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap")
        unreal.AssetToolsHelpers.get_asset_tools().duplicate_asset("sky_ambient", DEST, engine)
        unreal.EditorAssetLibrary.save_asset(f"{DEST}/sky_ambient")


WHOLE = 64 * 1024  # More than any shape needs, so all of its detail loads with it.
SCENERY = os.path.basename(os.path.normpath(SOURCE)) == "scenery"
sky()
if SCENERY:
    base.ONLY = "M_Scenery"
elif not ONLY:
    files()
base.material("M_Solid", unreal.BlendMode.BLEND_MASKED, solid)
base.material("M_Turf", unreal.BlendMode.BLEND_OPAQUE, turf)
base.material("M_Blaze", unreal.BlendMode.BLEND_TRANSLUCENT, blaze)
base.material("M_Ribbon", unreal.BlendMode.BLEND_TRANSLUCENT, ribbon)
base.material("M_Scenery", unreal.BlendMode.BLEND_OPAQUE, scenery)
if SCENERY:
    plant(SOURCE)
unreal.log("SOLIDS DONE")
