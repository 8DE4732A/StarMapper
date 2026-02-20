这份详细设计文档旨在指导你构建一个基于 **FastAPI** 和 **Astrometry.net API** 的星空摄影标注 Web 服务。该服务将支持用户上传照片，通过天文盲解获取坐标信息，并自动绘制星座连线。

---

## 1. 项目概述

本项目是一个轻量级的 Web 工具。

* **核心功能：** 接收用户上传的星空照片 -> 调用 Astrometry.net API 解析 -> 匹配星座数据 -> 在原图上绘制连线与标签 -> 返回标注后的图像。
* **技术栈：**
* **后端：** Python 3.12+, FastAPI, `uv` (包管理), `astroquery` (API 客户端), `astropy` (坐标转换), `Pillow` (图像处理)。
* **前端：** 静态 HTML + Tailwind CSS (CDN) + Vanilla JavaScript (原生脚本)。



---

## 2. 架构设计

### 2.1 系统架构图

```text
[用户浏览器] <--- HTTP/JSON ---> [FastAPI 后端] <--- HTTPS ---> [Astrometry.net API]
      |                                |
      +---- 上传原始图片 (.jpg) --------+
      |                                |
      +---- 下载标注图片 (.png) <-------+

```

### 2.2 核心模块

1. **API 网关 (FastAPI)：** 处理文件上传、任务状态查询和静态资源服务。
2. **解析服务 (Astrometry Client)：** 负责与 Astrometry.net 通信，获取 WCS (World Coordinate System) 数据。
3. **标注引擎 (Annotator)：** 将天球坐标（RA/Dec）映射到像素坐标，并执行绘图逻辑。
4. **任务管理：** 异步处理耗时的解析任务（由于 API 响应可能在 30s 以上）。

---

## 3. 后端详细设计 (Python & FastAPI)

### 3.1 环境管理 (`uv`)

使用 `uv` 进行快速初始化和依赖管理：

```bash
# 初始化项目
uv init astro-labeler
cd astro-labeler

# 添加依赖
uv add fastapi uvicorn astroquery astropy pillow python-multipart

```

### 3.2 目录结构

```text
astro-labeler/
├── pyproject.toml      # 项目配置
├── app/
│   ├── main.py         # FastAPI 入口
│   ├── solver.py       # Astrometry API 逻辑
│   ├── processor.py    # 图像标注逻辑
│   └── data/           # 星座连线数据库 (JSON)
├── static/
│   └── index.html      # 前端页面
└── uploads/            # 临时存放上传和处理后的图片

```

### 3.3 核心逻辑：坐标映射

利用 `astropy.wcs` 模块，将星座点的赤经/赤纬 () 转换为照片上的像素坐标 ：

---

## 4. 前端详细设计 (Static Page)

页面采用简约设计，包含：

* **上传区域：** 支持拖拽上传的图片框。
* **状态反馈：** 解析过程中的 Loading 动画（因为解析较慢）。
* **结果对比：** 解析完成后，通过侧边栏或 Tab 切换查看“原始图”与“标注图”。

**技术实现：** 使用原生 `fetch` API 提交 `FormData`，并通过 `setInterval` 轮询后端任务状态。

---

## 5. API 接口设计

| 路径 | 方法 | 描述 |
| --- | --- | --- |
| `/` | GET | 返回静态主页 `index.html` |
| `/upload` | POST | 上传图片，返回 `job_id` |
| `/status/{job_id}` | GET | 查询任务进度 (Pending/Success/Failed) |
| `/result/{job_id}` | GET | 获取标注后的图片 URL |

---

## 6. 关键实现细节

### 6.1 星座数据来源

你需要一份星座连线的 RA/Dec 数据集。推荐使用简化版的 JSON 格式：

```json
{
  "Ori": [
    [[83.0, -8.2], [81.2, -5.3]], 
    [[81.2, -5.3], [78.6, -8.2]]
  ]
}

```

* **注：** 如果不想手动整理，可以使用 `starplot` 库，它内置了 88 个星座的连线数据。

### 6.2 异步处理建议

Astrometry API 响应较慢，建议流程：

1. 用户上传图片。
2. 后端保存图片，返回一个 `job_id`，同时在后台启动 `Thread` 或 `Task`。
3. 前端每隔 3 秒请求一次 `/status/{job_id}`。
4. 解析完成后，前端展示图片。

---

## 7. 部署建议

* **本地开发：** 使用 `uv run uvicorn app.main:app --reload`。
* **API 密钥：** 需要在 Astrometry.net 注册并获取 API Key，通过环境变量 `ASTROMETRY_API_KEY` 传入。
* **存储：** 考虑到隐私和成本，建议 `uploads/` 文件夹下的图片在处理完成 1 小时后自动清理。

---