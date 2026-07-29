# 银河大厦共享办公 Demo

基于真实工位台账的**运营大盘**演示 + **扫码预约**共享工位。台账客户数据用于签约客户统计，不代表同时在场；**总可用工位 166 个**（3/11 层暂未投用，不计入），**目前可用约 79 个**。

## 快速启动

```bash
cd "/Users/yinhe/Desktop/Project/工位/demo/工位改造1"
python3 app.py
```

- **管理台**：http://127.0.0.1:8000/
- **扫码预约（C 端）**：http://127.0.0.1:8000/book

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

## Vercel 部署

本项目已适配 Vercel：静态页面走 `public/`，API 走 Python Serverless 函数。

### 方式一：Vercel CLI

```bash
cd "/Users/yinhe/Desktop/Project/工位/demo/工位改造1"
npm i -g vercel   # 如未安装
vercel            # 首次按提示登录并关联项目
vercel --prod     # 发布到生产环境
```

### 方式二：GitHub 导入

1. 将代码推送到 GitHub 仓库
2. 打开 [vercel.com/new](https://vercel.com/new)，导入该仓库
3. 框架选 **Other**，构建命令与 `vercel.json` 已配置好，直接 Deploy

### 部署后访问

- **管理台**：`https://你的域名.vercel.app/admin/`
- **扫码预约**：`https://你的域名.vercel.app/book`

构建阶段会执行 `scripts/prepare_vercel.py`：从 `工位台账_最终版.csv` 生成数据库，并复制前端静态资源到 `public/`。

> **说明**：Vercel 上 SQLite 运行在 `/tmp`，同一实例内可读写扫码预约数据，但冷启动或实例轮换后可能重置。演示环境可接受；生产环境建议改用 Turso / Postgres 等外部数据库。

## 项目结构

```
ledger_loader.py    # CSV 台账解析
models.py           # 物理容量等常量
booking_engine.py   # 扫码预约与名额校验
storage.py          # 持久化（无测试种子数据）
galaxy_api.py       # 共享 API 逻辑（本地 + Vercel）
api/index.py        # Vercel Serverless 入口
web/admin/          # 管理台
web/client/         # 扫码预约端
```
