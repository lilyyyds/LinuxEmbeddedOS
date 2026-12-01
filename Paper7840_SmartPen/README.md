# Sensors 2022, 22(20), 7840：智能笔研究资料

整理日期：2026-11-16。

## 当前状态

- 已下载论文原始 PDF：`paper/sensors-22-07840.pdf`（带封面，16 页）。
- 已核实论文方法及数据链接，见 `research/PAPER_REVIEW.md`。
- 已编写现有 LIS3DH 硬件的采集操作方案，见 `research/COLLECTION_PROTOCOL.md`。
- 已整理摄像头图像校正方案，见 `research/PHOTO_RECTIFICATION.md`。
- 已在相邻仓库 `../ECE5725FinalProject/` 实现现有硬件采集程序 `accel_app.py`、DTW 模板匹配以及可选照片校正；见该仓库 `README.md`。
- **没有实现或训练论文的九通道神经网络，没有论文精度复现结果。**
- 作者数据集链接当前返回 404，未获取原始数据或训练代码；不能宣称完整复现。

## 三种工作范围

1. 现有硬件实验（推荐先做）：树莓派 + LIS3DH + piTFT，采集真实三轴数据，建立单字符模板匹配基线。这是简化实验。
2. 论文算法重建：实现数据预处理和论文模型，明确所有未公开参数的选择；需要可用的九通道数据才能做对应实验。重建代码不等于复现精度。
3. 完整实验复现：取得作者原始数据、划分方法和实现细节，或构建相当的六轴 IMU + 三力传感器硬件重新采集。自采数据结果应单独报告。

照片旋转和透视校正属于现有 camera_app.py 的另一项改进，不能作为这篇智能笔论文的复现结果。

## 来源

- 论文：https://www.mdpi.com/1424-8220/22/20/7840
- DOI：https://doi.org/10.3390/s22207840
- PMC 全文：https://pmc.ncbi.nlm.nih.gov/articles/PMC9612168/
- PDF：https://mdpi-res.com/d_attachment/sensors/sensors-22-07840/article_deploy/sensors-22-07840-with-cover.pdf?version=1668526269
- 作者在论文中给出的数据集：https://github.com/tsgtdss583/DigitalPen-Dataset

2026-11-16：GitHub 连接器及网页访问均返回数据仓库 404；按仓库名、作者名搜索未找到可确认的替代下载地址。404 不足以判断是删除、改名还是访问权限问题。

PDF 保留原作者版权和许可说明；本目录中的笔记是本次项目的研究整理。
