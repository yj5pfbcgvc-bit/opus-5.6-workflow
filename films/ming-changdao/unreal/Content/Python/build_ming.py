"""Builds the whole short inside Unreal: imports assets, makes materials, level, lights and the Level Sequence.
Run from the editor:  Tools > Execute Python Script... > Content/Python/build_ming.py
Safe to run again: it replaces what it made under /Game/Ming."""
import json, os, unreal as u

ROOT = u.Paths.convert_relative_path_to_full(u.Paths.project_dir())
SRC = os.path.join(ROOT, 'SourceAssets')
D = json.load(open(os.path.join(SRC, 'scene.json'), encoding='utf-8'))
PKG = '/Game/Ming'

# ---- look: tune these first
FSTOP = 11.0            # camera aperture, same as version 5 in Blender; lower = more background blur (version 4 was 5.0)
EXPOSURE_BIAS = 0.25    # brightness in stops; FSTOP does not change it, see 'apply_physical_camera' below
DETAIL_NORMAL = 1.0     # cloth and leather relief, 0 = off
AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
ACT = u.get_editor_subsystem(u.EditorActorSubsystem)
LEV = u.get_editor_subsystem(u.LevelEditorSubsystem)
# the classic FBX importer honours the options below
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')


TU = getattr(u, 'MovieSceneTimeUnit', None) or u.SequenceTimeUnit  # renamed in later 5.x


def task(name, dest, opt=None):
    t = u.AssetImportTask()
    t.filename = os.path.join(SRC, name); t.destination_path = dest
    t.automated = True; t.replace_existing = True; t.save = True
    if opt: t.options = opt
    AT.import_asset_tasks([t])
    got = [EAL.load_asset(p) for p in t.imported_object_paths]
    if not [g for g in got if g] and name.lower().endswith('.fbx'):
        # the classic importer may be gone in this engine version: let Interchange import with its defaults
        u.log_warning('classic FBX import gave nothing for %s, trying Interchange' % name)
        u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 1')
        t.options = None; AT.import_asset_tasks([t])
        got = [EAL.load_asset(p) for p in t.imported_object_paths] or [EAL.load_asset(p) for p in EAL.list_assets(dest) if name[:-4] in p]
        u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    got = [g for g in got if g]
    if not got: raise RuntimeError('Import failed, stopping: ' + name)
    return got


def textures():
    T = {}
    for f in sorted(os.listdir(SRC)):
        if f.lower().endswith(('.png', '.jpg', '.tga')):
            for a in task(f, PKG + '/Textures'):
                if isinstance(a, u.Texture2D):
                    if f.endswith('_n.png'):
                        a.set_editor_property('srgb', False)
                        a.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_NORMALMAP)
                        EAL.save_loaded_asset(a)
                    elif f in MASKS:
                        a.set_editor_property('srgb', False)
                        a.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_MASKS)
                        EAL.save_loaded_asset(a)
                    T[f] = a
    return T


MASKS = {d['tex'] for d in D['materials'].values() if d.get('mask')} | {'noise.png'} | {d['rough_tex'] for d in D['materials'].values() if d.get('rough_tex')} | {d['detail']['height'] for d in D['materials'].values() if d.get('detail')}


def material(name, d, T):
    path = PKG + '/Materials/M_' + name
    if EAL.does_asset_exist(path): EAL.delete_asset(path)
    m = AT.create_asset('M_' + name, PKG + '/Materials', u.Material, u.MaterialFactoryNew())
    E = lambda c, x, y: MEL.create_material_expression(m, c, x, y)
    C = MEL.connect_material_expressions
    P = MEL.connect_material_property
    MP = u.MaterialProperty

    def rgb(v, x, y):
        e = E(u.MaterialExpressionConstant3Vector, x, y); e.set_editor_property('constant', u.LinearColor(v[0], v[1], v[2], 1)); return e

    def num(v, x, y):
        e = E(u.MaterialExpressionConstant, x, y); e.set_editor_property('r', float(v)); return e

    def lerp(a, b, f, out, x, y):
        e = E(u.MaterialExpressionLinearInterpolate, x, y); C(a, '', e, 'A'); C(b, '', e, 'B'); C(f, out, e, 'Alpha'); return e

    def sample(f, x, y, mask):
        e = E(u.MaterialExpressionTextureSample, x, y); e.set_editor_property('texture', T[f])
        e.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_MASKS if mask else u.MaterialSamplerType.SAMPLERTYPE_COLOR); return e
    n = sample('noise.png', -900, 300, True)
    col = lerp(rgb(d['base2'], -900, -200), rgb(d['base'], -900, -50), n, 'G', -600, -100)
    rough = lerp(num(d['rough'][0], -900, 550), num(d['rough'][1], -900, 620), n, 'G', -600, 500)
    metal = num(d['metal'], -600, 250)
    t = d.get('tex')
    if t and t in T:
        s = sample(t, -900, 0, bool(d.get('mask')))
        if d.get('inlay'):
            col = lerp(col, rgb(d['inlay'], -600, -250), s, 'R', -350, -100)
            rough = lerp(rough, num(.36, -600, 650), s, 'R', -350, 500)
            metal = None; P(s, 'R', MP.MP_METALLIC)
        else:
            mul = E(u.MaterialExpressionMultiply, -350, -100); C(s, 'G' if d.get('mask') else 'RGB', mul, 'A')
            if d.get('alpha'): C(num(.5, -600, -250), '', mul, 'B')
            else: C(col, '', mul, 'B')
            col = mul
            if d.get('alpha'):
                m.set_editor_property('blend_mode', u.BlendMode.BLEND_MASKED); m.set_editor_property('two_sided', True)
                P(s, 'A', MP.MP_OPACITY_MASK)
    if d.get('normal') and d['normal'] in T:
        q = E(u.MaterialExpressionTextureSample, -350, 800); q.set_editor_property('texture', T[d['normal']])
        q.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_NORMAL); nrm = q
    else: nrm = None
    dt = d.get('detail')
    if dt and dt['normal'] in T and dt['height'] in T:   # linen, hessian or leather close-up, tiled on its own scale
        uv = E(u.MaterialExpressionTextureCoordinate, -1200, 1000); uv.set_editor_property('u_tiling', dt['tiling']); uv.set_editor_property('v_tiling', dt['tiling'])
        dn = E(u.MaterialExpressionTextureSample, -900, 1000); dn.set_editor_property('texture', T[dt['normal']]); dn.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_NORMAL); C(uv, '', dn, 'UVs')
        k = dt['strength'] * DETAIL_NORMAL
        if nrm:   # add the slopes of both normals, keep the height of the base one; the engine normalises the result
            sl = E(u.MaterialExpressionMultiply, -600, 1000); C(dn, 'RGB', sl, 'A'); C(rgb((k, k, 0), -900, 1200), '', sl, 'B')
            ad = E(u.MaterialExpressionAdd, -200, 900); C(nrm, 'RGB', ad, 'A'); C(sl, '', ad, 'B'); P(ad, '', MP.MP_NORMAL)
        else: P(dn, 'RGB', MP.MP_NORMAL)
        dh = sample(dt['height'], -900, 1350, True); C(uv, '', dh, 'UVs')
        sh = E(u.MaterialExpressionMultiply, -150, -100); C(col, '', sh, 'A'); C(lerp(num(.45, -900, 1550), num(1.25, -900, 1620), dh, 'G', -600, 1450), '', sh, 'B'); col = sh
    elif nrm: P(nrm, 'RGB', MP.MP_NORMAL)
    if d.get('rough_tex') in T:   # skin: wet patches, drops and matt dirt
        rs = sample(d['rough_tex'], -900, 1800, True); rough = E(u.MaterialExpressionMultiply, -600, 1800); C(rs, 'G', rough, 'A'); C(num(1.0, -900, 2000), '', rough, 'B')
    if d.get('coat'):   # rain film: the Blender clear coat becomes lower roughness here
        wet = E(u.MaterialExpressionMultiply, -200, 500); C(rough, '', wet, 'A'); C(num(1 - .6 * d['coat'], -350, 700), '', wet, 'B'); rough = wet
    P(col, '', MP.MP_BASE_COLOR); P(rough, '', MP.MP_ROUGHNESS)
    if metal: P(metal, '', MP.MP_METALLIC)
    if name.startswith('ban') or name in ('redhair', 'feather', 'tile'): m.set_editor_property('two_sided', True)
    MEL.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    return m


def fbx_static():
    o = u.FbxImportUI(); o.import_mesh = True; o.import_as_skeletal = False; o.import_materials = False; o.import_textures = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    o.static_mesh_import_data.combine_meshes = True; o.static_mesh_import_data.build_nanite = True
    o.static_mesh_import_data.auto_generate_collision = False; o.static_mesh_import_data.generate_lightmap_u_vs = False
    return o


def fbx_skeletal():
    o = u.FbxImportUI(); o.import_mesh = True; o.import_as_skeletal = True; o.import_animations = True
    o.import_materials = False; o.import_textures = False; o.create_physics_asset = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    o.anim_sequence_import_data.animation_length = u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME
    return o


def slot(name):
    return str(name).split('.')[0]


def dress(mesh, M):
    skel = isinstance(mesh, u.SkeletalMesh)
    prop = 'materials' if skel else 'static_materials'
    L = list(mesh.get_editor_property(prop)); out = []
    for s in L:
        nm = str(s.get_editor_property('imported_material_slot_name')) or str(s.get_editor_property('material_slot_name'))
        if nm in M: s.set_editor_property('material_interface', M[nm])
        else: u.log_warning('%s: no material for slot %s' % (mesh.get_name(), nm))
        out.append(s)
    mesh.set_editor_property(prop, out); EAL.save_loaded_asset(mesh)


def key_transform(binding, tr):
    t = binding.add_track(u.MovieScene3DTransformTrack); s = t.add_section(); s.set_range(1, D['frames'] + 1)
    ch = s.get_all_channels()
    for i, (p, r) in enumerate(zip(tr['loc'], tr['rot_rpy'])):
        for c, v in zip(ch[:6], p + r):   # order: location xyz, rotation roll pitch yaw
            c.add_key(u.FrameNumber(i + 1), v, 0.0, TU.DISPLAY_RATE, u.MovieSceneKeyInterpolation.LINEAR)


def key_visibility(binding, first):
    if first <= 1: return
    t = binding.add_track(u.MovieSceneVisibilityTrack); t.set_property_name_and_path('bHidden', 'bHidden'); s = t.add_section(); s.set_range(1, D['frames'] + 1)
    c = s.get_all_channels()[0]; c.add_key(u.FrameNumber(1), False); c.add_key(u.FrameNumber(first), True)


def main():
    with u.ScopedSlowTask(6, 'Building the Ming short') as prog:
        prog.make_dialog(True)
        prog.enter_progress_frame(1, 'Textures'); T = textures()
        prog.enter_progress_frame(1, 'Materials'); M = {k: material(k, d, T) for k, d in D['materials'].items()}
        prog.enter_progress_frame(1, 'Meshes')
        ST, SK, AN = {}, {}, {}
        for n in D['env'] + sorted({w['mesh'] for w in D['weapons'].values()}):
            for a in task(n + '.fbx', PKG + '/Meshes', fbx_static()):
                if isinstance(a, u.StaticMesh): dress(a, M); ST[n] = a
        for n in D['characters']:
            for a in task('SK_%s.fbx' % n, PKG + '/Characters/' + n, fbx_skeletal()):
                if isinstance(a, u.SkeletalMesh): dress(a, M); SK[n] = a
                if isinstance(a, u.AnimSequence): AN[n] = a
            if n not in AN:
                for p in EAL.list_assets(PKG + '/Characters/' + n):
                    a = EAL.load_asset(p)
                    if isinstance(a, u.AnimSequence): AN[n] = a
        prog.enter_progress_frame(1, 'Level')
        mp = PKG + '/Maps/Street'
        if EAL.does_asset_exist(mp): LEV.load_level(mp); ACT.destroy_actors([a for a in ACT.get_all_level_actors() if not isinstance(a, (u.WorldSettings, u.LevelScriptActor, u.Brush))])
        else: LEV.new_level(mp)
        Z, R0 = u.Vector(0, 0, 0), u.Rotator(0, 0, 0)
        for n in D['env']:
            if n in ST: a = ACT.spawn_actor_from_object(ST[n], Z, R0); a.set_actor_label(n)
        acts = {}
        for n, w in D['weapons'].items():
            a = ACT.spawn_actor_from_object(ST[w['mesh']], Z, R0); a.set_actor_label(n)
            a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE); acts[n] = a
        for n in D['characters']:
            a = ACT.spawn_actor_from_object(SK[n], Z, R0); a.set_actor_label(n); acts[n] = a
        for l in D['lights']:
            if l['name'].endswith('_ground'): continue   # Blender-only copies, would light the scene twice
            if l['type'] == 'POINT':
                a = ACT.spawn_actor_from_class(u.PointLight, u.Vector(*l['loc']), R0); c = a.point_light_component
                c.set_editor_property('intensity_units', u.LightUnits.LUMENS); c.set_editor_property('source_radius', 45.0); c.set_editor_property('attenuation_radius', 3000.0)
                c.set_intensity(l['watts'] * 70); c.set_light_color(u.LinearColor(*l['color'], 1)); c.set_editor_property('volumetric_scattering_intensity', 2.5); c.set_mobility(u.ComponentMobility.MOVABLE); a.set_actor_label(l['name'])
            else:
                a = ACT.spawn_actor_from_class(u.RectLight, u.Vector(*l['loc']), u.Rotator(*l['rot_rpy'])); c = a.rect_light_component
                c.set_editor_property('intensity_units', u.LightUnits.LUMENS); c.set_editor_property('source_width', l['size'] * 100.0); c.set_editor_property('source_height', l['size'] * 100.0); c.set_editor_property('attenuation_radius', 6000.0)
                c.set_intensity(l['watts'] * 70); c.set_light_color(u.LinearColor(*l['color'], 1)); c.set_mobility(u.ComponentMobility.MOVABLE); a.set_actor_label(l['name'])
        # markers to swap for Niagara systems; the label says which frame they fire on
        mk = [('FX_Fire_%d' % i, p) for i, p in enumerate(D['fires'])] + [('FX_Rain', [0, -900, 700])]
        mk += [('FX_%s_f%d' % (k, round(f)), [p[0] * 100, -p[1] * 100, p[2] * 100]) for k in ('sparks', 'blood') for f, p in D[k]]
        for n, p in mk:
            a = ACT.spawn_actor_from_class(u.TargetPoint, u.Vector(*p), R0); a.set_actor_label(n); a.set_folder_path('FX_Placeholders')
        s = ACT.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 3000), u.Rotator(0, -38, 90)); s.set_actor_label('ColdSky')
        s.light_component.set_intensity(3.0); s.light_component.set_light_color(u.LinearColor(.62, .76, 1, 1)); s.light_component.set_mobility(u.ComponentMobility.MOVABLE)
        ACT.spawn_actor_from_class(u.SkyAtmosphere, Z, R0)
        k = ACT.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500), R0); k.light_component.set_mobility(u.ComponentMobility.MOVABLE); k.light_component.set_editor_property('real_time_capture', True)
        f = ACT.spawn_actor_from_class(u.ExponentialHeightFog, Z, R0); fc = f.component
        fc.set_editor_property('fog_density', .09); fc.set_editor_property('fog_height_falloff', .05); fc.set_editor_property('enable_volumetric_fog', True); fc.set_editor_property('volumetric_fog_extinction_scale', 1.6)
        v = ACT.spawn_actor_from_class(u.PostProcessVolume, Z, R0); v.set_editor_property('unbound', True); q = v.get_editor_property('settings')
        for a, b in (('auto_exposure_method', u.AutoExposureMethod.AEM_MANUAL), ('auto_exposure_bias', EXPOSURE_BIAS), ('auto_exposure_apply_physical_camera_exposure', False), ('film_grain_intensity', .35), ('vignette_intensity', .55), ('scene_fringe_intensity', .6), ('motion_blur_amount', .5), ('bloom_intensity', .7), ('white_temp', 6100.0)):
            q.set_editor_property('override_' + a, True); q.set_editor_property(a, b)
        v.set_editor_property('settings', q)
        prog.enter_progress_frame(1, 'Sequence')
        sp = PKG + '/Cinematics'
        if EAL.does_asset_exist(sp + '/LS_Ming'): EAL.delete_asset(sp + '/LS_Ming')
        seq = AT.create_asset('LS_Ming', sp, u.LevelSequence, u.LevelSequenceFactoryNew())
        seq.set_display_rate(u.FrameRate(D['fps'], 1)); seq.set_playback_start(1); seq.set_playback_end(D['frames'] + 1)
        for n, w in D['weapons'].items():
            b = seq.add_possessable(acts[n]); key_transform(b, w); key_visibility(b, D['visible_from'].get(n, 1))
        for n in D['characters']:
            b = seq.add_possessable(acts[n]); key_visibility(b, D['visible_from'].get(n, 1))
            if n in AN:
                t = b.add_track(u.MovieSceneSkeletalAnimationTrack); x = t.add_section(); x.set_range(1, D['frames'] + 1)
                p = x.get_editor_property('params'); p.set_editor_property('animation', AN[n]); x.set_editor_property('params', p)
        cam = ACT.spawn_actor_from_class(u.CineCameraActor, Z, R0); cam.set_actor_label('FPCamera'); cc = cam.get_cine_camera_component()
        fb = cc.get_editor_property('filmback'); fb.set_editor_property('sensor_width', float(D['sensor_width'])); fb.set_editor_property('sensor_height', D['sensor_width'] * 9 / 16); cc.set_editor_property('filmback', fb)
        cc.set_editor_property('current_focal_length', float(D['focal_length'])); cc.set_editor_property('current_aperture', FSTOP); cc.set_editor_property('custom_near_clipping_plane', 3.0) if hasattr(cc, 'custom_near_clipping_plane') else None
        fo = cc.get_editor_property('focus_settings'); fo.set_editor_property('focus_method', u.CameraFocusMethod.MANUAL); fo.set_editor_property('manual_focus_distance', 250.0); cc.set_editor_property('focus_settings', fo)
        b = seq.add_possessable(cam); key_transform(b, D['camera'])
        bc = seq.add_possessable(cc); t = bc.add_track(u.MovieSceneFloatTrack); t.set_property_name_and_path('ManualFocusDistance', 'FocusSettings.ManualFocusDistance'); x = t.add_section(); x.set_range(1, D['frames'] + 1)
        for f_, d_ in D['focus_cm']: x.get_all_channels()[0].add_key(u.FrameNumber(f_), d_)
        cut = seq.add_track(u.MovieSceneCameraCutTrack).add_section(); cut.set_range(1, D['frames'] + 1); cut.set_camera_binding_id(seq.get_binding_id(b))
        prog.enter_progress_frame(1, 'Saving')
        LEV.save_current_level(); EAL.save_directory(PKG, False, True)
        u.LevelSequenceEditorBlueprintLibrary.open_level_sequence(seq)
        u.log('Ming short is ready: open %s/LS_Ming and press play' % sp)


main()
