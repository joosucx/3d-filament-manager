# 3D 耗材管理系统

一个专为 **飞牛 fnOS NAS** 设计的 3D 打印耗材管理系统，通过 Docker 容器部署。

## ✨ 功能特性

- 📦 **耗材库存管理** — 品牌、材质、颜色、重量全记录
- 📝 **消耗记录** — 关联打印任务，自动扣减库存
- 🔔 **低库存预警** — 可自定义预警阈值，一目了然
- 📊 **统计图表** — 材质分布、颜色分布、消耗趋势
- 🏆 **用量排行** — 找出最常用的耗材
- ⬇️ **数据导出** — 一键导出 CSV 备份
- 🌙 **深色界面** — 护眼暗色主题

## 🚀 飞牛 NAS 部署

### 方法一：使用 NAS 专用配置（推荐）

```bash
# 1. 在 NAS 上创建目录
mkdir -p /vol1/1000/docker/3d-filament-manager/data

# 2. 上传项目文件到 NAS
# 将整个 3d-filament-manager 文件夹上传到 NAS 任意位置

# 3. 进入项目目录，构建并启动
cd /path/to/3d-filament-manager
docker compose -f docker-compose.nas.yml up -d --build

# 4. 查看运行状态
docker ps | grep 3d-filament
```

### 方法二：飞牛 NAS Docker 图形界面部署

1. 打开飞牛 Docker 管理界面
2. 上传 `Dockerfile` 和所有源码文件
3. 构建镜像：`3d-filament-manager:latest`
4. 创建容器，配置：
   - **端口映射**：`8765 → 8000`
   - **目录挂载**：`/vol1/1000/docker/3d-filament-manager/data → /data`
   - **环境变量**：`TZ=Asia/Shanghai`

### 访问地址

```
http://192.168.1.10:8765
```

## 📁 目录结构

```
3d-filament-manager/
├── Dockerfile                 # 合并构建（推荐）
├── docker-compose.yml         # 本地开发用
├── docker-compose.nas.yml     # 飞牛 NAS 专用
├── backend/
│   ├── main.py               # FastAPI 后端
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   └── index.html            # 单页前端应用
└── data/                     # 数据目录（自动创建）
    └── filament.db           # SQLite 数据库
```

## 🔧 常用命令

```bash
# 启动
docker compose -f docker-compose.nas.yml up -d

# 停止
docker compose -f docker-compose.nas.yml down

# 查看日志
docker logs 3d-filament-manager -f

# 重新构建（更新代码后）
docker compose -f docker-compose.nas.yml up -d --build

# 备份数据库
cp /vol1/1000/docker/3d-filament-manager/data/filament.db ./filament_backup.db
```

## 📡 API 文档

启动后访问 `http://192.168.1.10:8765/docs` 查看完整 API 文档（FastAPI 自动生成）。

## 🛠️ 修改端口

编辑 `docker-compose.nas.yml`，将 `8765:8000` 中的 `8765` 改为你想要的端口。
