# 银河大厦共享办公 Demo

基于真实工位台账的**运营大盘**演示 + **扫码预约**共享工位。台账客户数据用于签约客户统计，不代表同时在场；**总可用工位 166 个**（3/11 层暂未投用，不计入），**目前可用约 79 个**。

## 快速启动（本地）

```bash
cd "/Users/yinhe/Desktop/Project/工位/demo/工位改造1"
python3 app.py
```

- **管理台**：http://127.0.0.1:8000/
- **扫码预约（C 端）**：http://127.0.0.1:8000/book

## 线上部署（推荐 Render）

本项目是标准 Python 网站，**不适合 Vercel**。推荐用 [Render](https://render.com) 部署：连 GitHub 后自动运行 `python app.py`，和本地一样。

### 第 1 步：确保代码在 GitHub

仓库地址：https://github.com/zkyelin-cell/galaxy-office-demo

如果还没推送，在终端执行：

```bash
cd "/Users/yinhe/Desktop/Project/工位/demo/工位改造1"
git add .
git commit -m "切换到 Render 部署"
git push
```

### 第 2 步：注册 Render

1. 打开 https://render.com
2. 点 **Get Started**，选 **Sign up with GitHub**
3. 用 `zkyelin-cell` 登录并授权

### 第 3 步：创建 Web Service

1. 登录后点 **New +** → **Web Service**
2. 找到 **galaxy-office-demo**，点 **Connect**
3. 按下面填写：

| 选项 | 填什么 |
|------|--------|
| Name | `galaxy-office-demo`（随意） |
| Region | 选离你近的，如 Singapore |
| Branch | `main` |
| Runtime | **Python 3** |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python app.py` |
| Instance Type | **Free** |

4. 点 **Create Web Service**

### 第 4 步：等待部署

- 首次约 2～5 分钟，日志出现 `Galaxy Tower demo running` 即成功
- 顶部会显示网址，例如：`https://galaxy-office-demo.onrender.com`

### 部署后访问

| 页面 | 地址 |
|------|------|
| 管理台 | `https://你的域名.onrender.com/` |
| 扫码预约 | `https://你的域名.onrender.com/book` |

> **说明**：免费版一段时间没人访问会休眠，第一次打开可能要等 30～60 秒唤醒。

## 业务说明

| 概念 | 说明 |
|------|------|
| 签约客户 | 来自 `工位台账_最终版.csv`，用于大盘管理 |
| 总可用工位 | 166 个（不含 3/11 层暂未投用） |
| 目前可用 | 约 79 个（随扫码到场动态变化） |
| 今日到场 | 仅统计扫码预约后**签到使用中**的人数 |
| 扫码预约 | C 端模拟扫码 → 选时段/楼层 → 获得通行码 |

**注意**：约 1285 名签约客户 ≠ 同时在场。744 条为「租期中」租约记录数，客户数以去重 ID 为准。

## 管理台 Tab

1. **实时监控** — 总可用工位、签约客户、今日到场
2. **扫码预约** — 扫码预约订单管理
3. **即将到期** — 90/60/30 天内租约到期客户，支持续租跟进与详情下钻
4. **工位台账** — 1500+ 条租约记录检索
5. **运营大盘** — 全楼态势、即将到期客户、告警调度

## 扫码预约规则

- 开放楼层：17 楼（28 席）、19 楼（34 席）
- 3/11 层暂未投用，不计入可用工位池
- 时间：09:00–21:00，5 分钟粒度
- 按楼层容量控制同时段预约名额
- 免费，无需支付

## 项目结构

```
app.py              # 网站入口（本地 + Render 都用它）
galaxy_api.py       # API 逻辑
storage.py          # SQLite 持久化
ledger_loader.py    # CSV 台账解析
web/admin/          # 管理台
web/client/         # 扫码预约端
render.yaml         # Render 一键部署配置
```
