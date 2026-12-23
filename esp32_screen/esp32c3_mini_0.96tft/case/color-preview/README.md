# 外壳配色预览

浏览器里 360° 预览三个外壳零件(盖子 / 垫板·前面板 / 底面板)的装配效果与配色方案,辅助挑选耗材颜色。

## 使用

- 直接双击打开 `index.html`(需联网,从 CDN 加载 three.js)
- 拖拽旋转、滚轮缩放;`自动旋转` 开关转台展示
- 顶部方案按钮切换 6 套配色,下方色块标注每个零件的色名与色号
- `自定义` 方案:用取色器自由搭配盖子 / 前面板 / 底面板颜色与屏幕点缀色,实时生效;首次进入会以当前预设为起点,改过后自动记忆
- `分解视图` 把盖子上提、前面板前移,单独查看三件颜色

## 更新几何数据

STL 重新导出后(路径 `case/stl/`),在本目录运行:

```
python build_data.py
```

脚本按装配关系把三个 STL 变换到同一坐标系、量化内嵌进 `index.html`,无需再手动改页面。

> 说明：上面的 `index.html` 是早期 `case/stl/` 三件套基础配色页。官网 A/B/C/D1/D2/E/F 七款外壳使用下面的按款式独立分包数据。

## 更新官网七款变体几何

官网款式切换使用 `variants/A_shape_only`、`B_full`、`C_retro`、`D1_tv`、`D2_tv`、`E_eva`、`F_tiga` 的 STL。修改模型或重新导出后（D1/D2 用 `../variants/build_d_variants.py`，E 用 `../variants/build_e_variant.py`，F 用 `../variants/build_f_variant.py`），在本目录运行：

```
python build_variants_data.py
```

脚本会生成 `app/src/lib/caseVariantsData.ts` 加载器和 `app/src/lib/caseVariants/{A,B,C,D1,D2,E,F}.ts` 独立数据文件。各版 `stl/` 都只包含三件打印件；分色预览辅助层取自各版 `render/`（D 版 `trim`，E 版 `trim/signal/core`（E 中 `core` 为浅灰侧条分色层），F 版 `red/purple/dot`），不会混作额外打印件。
