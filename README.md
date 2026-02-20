# StarMapper

基于 FastAPI + Astrometry.net API 的星空摄影标注 Web 服务。上传星空照片后，系统自动解析星空坐标并绘制星座连线。

![示例图](demo.jpg)
## 功能

- 上传星空照片（JPEG / PNG，≤20MB）
- 调用 Astrometry.net 进行天文盲解（Plate Solving）
- 自动匹配并绘制 88 个星座连线与名称标签
- 在线对比原图与标注图，支持下载

## 技术栈

- **后端**: Python 3.12+, FastAPI, astroquery, astropy, Pillow
- **前端**: Tailwind CSS (CDN) + Vanilla JavaScript
- **包管理**: uv

## 快速开始

### 1. 安装依赖

```bash
uv sync
```

### 2. 获取 API Key

前往 [Astrometry.net](https://nova.astrometry.net) 注册账号并获取 API Key。

### 3. 启动服务

```bash
export ASTROMETRY_API_KEY="your_key_here"
uv run uvicorn app.main:app --reload
```

浏览器访问 http://localhost:8000

## 项目结构

```
StarMapper/
├── pyproject.toml          # 项目配置与依赖
├── app/
│   ├── main.py             # FastAPI 入口、路由、任务管理
│   ├── solver.py           # Astrometry.net API 封装
│   ├── processor.py        # 图像标注引擎 (WCS + Pillow)
│   └── data/
│       └── constellations.json  # 88 星座连线数据 (RA/Dec)
├── static/
│   └── index.html          # 前端页面
└── uploads/                # 运行时临时目录
```

## API

| 路径 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 前端页面 |
| `/upload` | POST | 上传图片，返回 `job_id` |
| `/status/{job_id}` | GET | 查询任务状态 |
| `/result/{job_id}` | GET | 获取原图与标注图 URL |

## 许可证

MIT
