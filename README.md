# 银河大厦共享办公 Demo

## 本地启动

**方式一（推荐）**：双击或在终端运行

```bash
cd "/Users/yinhe/Desktop/Project/工位/demo/工位改造1"
./start.sh
```

**方式二**：

```bash
python3 app.py
```

启动后访问：
- **管理台**：http://127.0.0.1:8000/
- **扫码预约**：http://127.0.0.1:8000/book

> 如果打不开，先确认终端里显示「Demo 已启动」，且没有报错。按 `Ctrl+C` 可停止服务。

---

## Vercel 部署（推荐）

代码已按 Vercel 官方方式配置好：
- **页面** → `public/` 静态文件（CDN 直接提供）
- **API** → `index.py` Flask 应用

### 第 1 步：推送代码

```bash
cd "/Users/yinhe/Desktop/Project/工位/demo/工位改造1"
git add .
git commit -m "Vercel Flask 部署"
git push
```

### 第 2 步：在 Vercel 重新部署

1. 打开 https://vercel.com ，进入你的 **galaxy-office-demo** 项目
2. 点 **Deployments** → 最新一条应自动开始构建
3. 如果没有，点 **Redeploy**
4. 确认设置：
   - **Framework Preset**：Other 或 Python
   - **Build Command**：`python3 scripts/prepare_vercel.py`（已在 vercel.json 配置）
   - **Root Directory**：`./`

### 第 3 步：等待变绿

日志里应看到：
```
Database ready: ... (2288 KB)
Static assets copied to public
Build Completed
```

### 部署后访问

| 页面 | 地址 |
|------|------|
| 管理台 | `https://galaxy-office-demo.vercel.app/admin/` |
| 扫码预约 | `https://galaxy-office-demo.vercel.app/book` |
| 首页 | `https://galaxy-office-demo.vercel.app/`（自动跳转管理台） |

---

## 业务说明

| 概念 | 说明 |
|------|------|
| 签约客户 | 来自 `工位台账_最终版.csv`，约 1285 名 |
| 总可用工位 | 166 个（不含 3/11 层暂未投用） |
| 目前可用 | 约 79 个（随扫码到场动态变化） |
| 扫码预约 | 开放 17 楼、19 楼，09:00–21:00，免费 |

## 项目结构

```
app.py                  # 本地开发入口
index.py                # Vercel Flask 入口（API）
galaxy_api.py           # API 业务逻辑
scripts/prepare_vercel.py  # Vercel 构建脚本
vercel.json             # Vercel 配置
web/admin/              # 管理台
web/client/             # 扫码预约
```
