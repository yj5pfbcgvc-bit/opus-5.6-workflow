"""Renders LS_Ming with Movie Render Queue to Saved/MovieRenders (EXR-free, 1080p PNG frames)."""
import unreal as u
q = u.get_editor_subsystem(u.MoviePipelineQueueSubsystem); Q = q.get_queue()
for j in list(Q.get_jobs()): Q.delete_job(j)
j = Q.allocate_new_job(u.MoviePipelineExecutorJob); j.map = u.SoftObjectPath('/Game/Ming/Maps/Street.Street'); j.sequence = u.SoftObjectPath('/Game/Ming/Cinematics/LS_Ming.LS_Ming')
c = j.get_configuration(); c.find_or_add_setting_by_class(u.MoviePipelineDeferredPassBase); c.find_or_add_setting_by_class(u.MoviePipelineImageSequenceOutput_PNG)
o = c.find_or_add_setting_by_class(u.MoviePipelineOutputSetting); o.output_resolution = u.IntPoint(1920, 1080)
a = c.find_or_add_setting_by_class(u.MoviePipelineAntiAliasingSetting); a.spatial_sample_count = 1; a.temporal_sample_count = 16; a.override_anti_aliasing = True; a.anti_aliasing_method = u.AntiAliasingMethod.AAM_NONE; a.engine_warm_up_count = 48; a.render_warm_up_count = 48
q.render_queue_with_executor(u.MoviePipelinePIEExecutor)
