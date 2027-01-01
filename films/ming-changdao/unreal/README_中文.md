# 明末长刀：虚幻引擎工程

这里是短片的 UE 工程骨架。模型、动作、镜头都来自 Blender 预演，由脚本在 UE 里自动搭好。

**脚本还没有在 UE 里实际运行过。** 它是按 UE 5.x 的 Python 接口写的，第一次运行可能要改几处。

## 使用步骤
1. 双击 `MingCombat.uproject`。提示版本不符时，选择你已安装的 UE 5 版本。
2. 菜单 Tools > Execute Python Script，选择 `Content/Python/build_ming.py`，等它导入完。
3. 打开 `/Game/Ming/Cinematics/LS_Ming`，按播放检查。
4. 执行 `Content/Python/render_ming.py`，用 Movie Render Queue 输出 1080p 图片序列，在 `Saved/MovieRenders`。

## 脚本会搭好的内容
- 第一人称双手、三名敌人、五名远处士兵，各带 372 帧骨骼动作（骨骼命名接近 UE 人体模型，方便重定向到 MetaHuman）
- 长刀、腰刀、长枪、藤牌的逐帧运动（第五版场景，动作同第四版，前两名敌人和冲刺步伐用动作捕捉），以及带对焦变化的电影摄影机
- 村街、城门楼、拒马、竹丛，PBR 材质，Lumen 灯光和体积雾

## 还要在 UE 里做的内容
- 敌人换成 MetaHuman，地面和墙面换成扫描素材
- 雨、火焰、火星、血点用 Niagara 重做（预演里是后期加的）。火焰位置有占位点，其余触发帧和位置在 `SourceAssets/scene.json` 的 `sparks`、`blood`、`wound`
- 裙甲在 Blender 里有防穿模处理，导出后没有，UE 里建议用布料模拟
- 焦木堆的余烬发光没有导出，需要在材质里加自发光
- 下摆泥污、布料浸湿、铁片锈迹、刀和衣服上的血迹只在 Blender 材质里，导出的是简化材质，需要在 UE 里重做
- 皮肤材质已接好三张图：`skin_tint.png`（泥、青筋、发红）、`skin_tint_n.png`（青筋、肌腱、指节纹）、`skin_rough.png`（湿斑、雨点、泥）
- 布料和皮革已接好细节法线和明暗：rough_linen、hessian_230、brown_leather
- `build_ming.py` 开头有三个好调的常量：`FSTOP`（光圈，数值越小背景越虚）、`EXPOSURE_BIAS`（亮度）、`DETAIL_NORMAL`（布纹深浅）。曝光已和光圈脱钩，改光圈不会变暗
- 灯光强度和曝光需要看着画面调

## 素材来源
| 内容 | 来源 | 许可 |
|---|---|---|
| 人体基础模型和骨骼 | MakeHuman / MPFB2（取自 anny 0.6.2 包） | CC0 |
| 地面、土墙、木料贴图，竹篮、陶罐 | Poly Haven：brown_mud_02、rough_plaster_broken、medieval_wood、castle_brick_07（调成青灰色）、rough_linen、hessian_230、brown_leather、wicker_basket_01、ceramic_vase_02 | CC0 |
| 冲刺、后退、倒地动作 | CMU Graphics Lab Motion Capture Database（mocap.cs.cmu.edu） | 可自由使用、修改、分发 |
| 第二名敌人第二刀的躯干动作 | Touché 剑术数据集，Dehesa 等，巴斯大学，researchdata.bath.ac.uk/754 | **CC BY 4.0，必须署名**，有改动 |
| 草、枯枝贴图 | OpenGameArt: 60-cc0-vegetation-textures | CC0 |
| 竹子 | OpenGameArt: free-bamboo-v1 | CC0 |
| 兵器碰撞声 | OpenGameArt: medieval-sound-effects-weapon-impacts | CC0 |
| 挥刀声 | OpenGameArt: swish-bamboo-stick-weapon-swhoshes | CC0 |
| 打击声、雨声 | OpenGameArt: hit-sounds, rain-loopable | CC0 |
| 兵器、甲胄、房屋、城楼 | 本项目自制 | |
