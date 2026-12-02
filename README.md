# 晚汐岛

一个可以在浏览器里散步的海岛。约 250 米的主步道从木码头通往玻璃花房和铜顶观海亭，另有一条沿岸回程小径。

![秋汐群岛傍晚实拍](previews/autumn-browser-overview.jpg)

## 秋汐群岛

打开 `/autumn.html` 进入参考图对应的三岛场景。默认使用傍晚光照。右下可切换时间、观景位置和步行模式，“全景”恢复构图。鼠标左键旋转或环顾，按住右键拖移，滚轮缩放。

在 Blender 中打开 `blender/autumn-archipelago.blend` 可以从原图机位检查整座群岛。地形、树林、建筑、码头分别保存在 `blender/autumn-ground.blend`、`blender/autumn-forest.blend`、`blender/autumn-landmarks.blend` 和 `blender/autumn-docks.blend`。各组的编辑源和网页 GLB 均保留，建筑漆色存放在 Pigment 顶点色属性中。建筑高清参考和生成提示词在 `blender/references/`。

三岛水线、湖岸、步道和建筑落地点统一在 `src/autumn-layout.js` 中标定。修改布局后，用后台 Blender 运行受影响的脚本，包括 `blender/build_autumn_ground.py`、`blender/build_autumn_forest.py`、`blender/build_autumn_docks.py` 和 `blender/build_autumn_terraces.py`，最后运行 `blender/assemble_autumn_archipelago.py` 汇总场景。网页版实时计算海浪、折射、泡沫和船迹，Blender 总场景使用独立的静态海面材质。

在观景菜单选择「灯塔礁壁近景」可观察岩板、崩石和潮湿带，选择「前滩与石阶近景」可查看三组石阶和浅海礁群。`blender/references/autumn-tidal-limestone.png` 是按两张参考截图生成的岩壁建模效果图。院墙、挡土墙与三组滨海楼梯另存于 `blender/autumn-terraces.blend`。

四个时段的天空、海面和内湖反射使用同一组全天球环境图。Blender 总场景内嵌了 4K 傍晚全景，支持的桌面浏览器使用 8K 傍晚全景。以下 Poly Haven 素材按傍晚、清晨、上午和下午排列。将它们的 Tonemapped JPG 下载到同一目录，再运行 `python blender/bake_autumn_skies.py <JPG文件夹>` 即可重新生成。 [Kloppenheim 06](https://polyhaven.com/a/kloppenheim_06_puresky) · [Belfast Sunset](https://polyhaven.com/a/belfast_sunset_puresky) · [Kloppenheim 05](https://polyhaven.com/a/kloppenheim_05_puresky) · [Kloofendal 48d Partly Cloudy](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky)

## 运行

在项目目录执行：

```sh
npm ci
npm run dev
```

打开终端显示的本地地址。`/` 是晚汐岛，`/autumn.html` 是秋汐群岛。浏览器需支持 WebGL 2。运行 `npm run build` 会生成生产构建到 `dist`。

## 操作

- **俯瞰**支持拖动旋转和滚轮或双指缩放。右上角可选海湾斜看、从岬角看或全岛顶视。
- **步行**支持 WASD 或方向键移动，拖动环顾，滚轮或双指缩放视野。触屏设备会显示移动按钮。
- 点花房、码头等地标可前往对应的观景位置。
- 鼠标右键按住画面拖动，俯瞰时平移视野，步行时沿地面前后或横向移动。松开右键结束拖移。
- **沿步道散步**以正常步速沿主路线前进，可暂停。手动移动也会退出自动散步。
- 点击底部地点可直达木码头、玻璃花房、观海亭、椰林沙湾、樱花秋千或海景泳池。在秋千附近点击 **轻推秋千**，座板会随麻绳摆动，再慢慢停下。泳池可沿池岸散步。
- 首屏为上午 10:00。顶部可以切换清晨、上午、下午或傍晚，太阳、云层受光、海面反光、阴影和窗灯会随之变化。
- 点击**声音关**开启环境录音。走向海岸时浪声更明显，偶尔能听见飞过的海鸥。

## 海面与草坡

三层风海谱分别覆盖 185、45 和 9 米的重复区域。浏览器的 Web Worker 通过二维逆 FFT 生成 20 秒的循环，渲染器在相邻两个波场之间连续插值。三列朝岸涌浪叠加在风浪上。近岸冲滩周期为 5 秒，水线与湿沙共用同一个相位。远山、云层和水中的天空共用同一个着色函数，船和陆地使用波面扭曲的平面倒影。

草坡按同一片疏密分布铺设实拍地表纹理、草叶和草穗。近景能看到草叶弯曲和贴地矮草，远处的草地颜色由地表材质延续。触屏设备使用较短的草叶可见距离与较小的倒影纹理。

## Blender 资产

源文件和重建脚本都在 `blender` 目录。浏览器加载 `public/models` 中的 GLB 文件。

| Blender 源文件 | 可编辑内容 | 重建脚本 |
| --- | --- | --- |
| `evening-tide-assets.blend` | 房屋、花房、木船、码头、海鸥、乔木、花卉等 13 组资产 | `build_assets.py` |
| `island-landscape.blend` | 岛体和五条石径 | `build_landscape.py` |
| `shore-rocks.blend` | 六种海蚀礁石及其修改器 | `build_rocks.py` |
| `meadow.blend` | 高草、草穗和贴地矮草，含近景、远景与触屏网格 | `build_meadow.py` |
| `coastal-trees.blend` | 椰子树和粉色樱花树的不同姿态 | `build_coastal_trees.py` |
| `garden-swing.blend` | 木架、吊钩、麻绳、绳结和座板 | `build_swing.py` |
| `tidal-pool.blend` | 海景泳池、池岸与入水扶梯 | `build_pool.py` |

例如，从项目目录使用 Blender 5.3 重建码头与房屋所在的资产库：

```sh
blender --background --factory-startup --python blender/build_assets.py
```

每个脚本都会重新写入其对应的 Blender 源文件与 GLB。网页中的风、潮水、日照与行走交互由 Three.js 驱动。改变岛体轮廓或步道高程时，应同步调整共用的地形与步行参数，再运行 `build_landscape.py` 重建可见网格。

步道的铺石纹理由 `blender/bake_paving.py` 单独重建。它使用 Cycles 将高模的底色、切线空间法线和环境光遮蔽烘焙到 `public/textures/pavers-*.png`。

地表和建筑采用 Poly Haven 的 CC0 实拍纹理。沙滩使用 Rob Tuytel 的海岸沙地扫描，Blender 地形中的沙层权重控制沙、岩与草坡的过渡。六种礁石使用同作者的灰色海边岩面扫描。在网页中，底色、法线和粗糙度都按同一米制比例从三个方向投射。[Coast Sand 02](https://polyhaven.com/a/coast_sand_02) · [Rock 3](https://polyhaven.com/a/rock_3) · [Sparse Grass](https://polyhaven.com/a/sparse_grass) · [Rock 01](https://polyhaven.com/a/rock_01) · [Beige Wall 002](https://polyhaven.com/a/beige_wall_002)

## 录音来源

- 海浪录音由 SamsterBirdies 在 Whidbey Island 采录，授权为 CC0。项目使用经剪辑及接缝交叉淡化的版本。 [Calm ocean waves](https://freesound.org/people/SamsterBirdies/sounds/578524/)
- 鸥鸣由 avphillips 采录，公开为公有领域素材。项目使用经轻度滤波和转码的版本。 [Gull 2](https://commons.wikimedia.org/wiki/File:Gull_2.ogg)
