# 部署指南

本项目支持 **免费部署** 到 Fly.io（后端）+ Vercel（前端）。

## 📋 前置要求

- GitHub 账号
- Fly.io 账号（免费额度：3个VM + 3GB存储）
- Vercel 账号（免费额度：100GB流量/月）

---

## 🚀 一键部署步骤

### Step 1: Fork 或 Clone 项目

```bash
git clone https://github.com/McG61/quant-mc.git
cd quant-mc
```

### Step 2: 部署后端到 Fly.io

#### 2.1 安装 Fly CLI

```bash
# macOS
brew install flyctl

# Linux
curl -L https://fly.io/install.sh | sh
```

#### 2.2 登录 Fly.io

```bash
flyctl auth login
```

#### 2.3 创建应用和存储卷

```bash
cd backend

# 创建应用
flyctl apps create quant-mc

# 创建持久化存储卷（1GB，免费）
flyctl volumes create quant_data --region nrt --size 1

# 首次部署
flyctl deploy --remote-only
```

#### 2.4 设置环境变量（可选）

```bash
# 设置通知 Webhook（可选）
flyctl secrets set FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/xxx
flyctl secrets set WECOM_WEBHOOK_URL=https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx
```

部署完成后，后端 API 地址：`https://quant-mc.fly.dev`

### Step 3: 部署前端到 Vercel

#### 3.1 连接 GitHub 仓库

1. 打开 https://vercel.com/new
2. 选择 `quant-mc` 仓库
3. 配置项目：
   - **Framework Preset**: Vite
   - **Root Directory**: `frontend`
   - **Build Command**: `pnpm build`
   - **Output Directory**: `dist`

4. 点击 **Deploy**

#### 3.2 获取 Vercel 配置信息

部署完成后，在 Vercel 项目设置中获取：

- `VERCEL_ORG_ID`：项目设置 → General → Team ID
- `VERCEL_PROJECT_ID`：项目设置 → General → Project ID
- `VERCEL_TOKEN`：账号设置 → Tokens → Create Token

### Step 4: 配置 GitHub Actions 自动部署

在 GitHub 仓库设置中添加 Secrets：

**Settings → Secrets and variables → Actions → New repository secret**

| Secret 名称 | 说明 | 获取方式 |
|------------|------|---------|
| `FLY_API_TOKEN` | Fly.io API Token | `flyctl auth token` 命令获取 |
| `VERCEL_TOKEN` | Vercel Token | Vercel 账号设置 → Tokens |
| `VERCEL_ORG_ID` | Vercel Team ID | Vercel 项目设置 |
| `VERCEL_PROJECT_ID` | Vercel Project ID | Vercel 项目设置 |

配置完成后，每次推送到 `main` 分支会自动部署。

---

## 🔧 本地开发

### 后端

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 配置
uvicorn app.main:app --reload --port 8000
```

### 前端

```bash
cd frontend
pnpm install
cp .env.example .env
# 编辑 .env 配置 API 地址
pnpm dev
```

---

## 📊 资源用量（免费额度内）

| 服务 | 资源 | 使用量 | 免费额度 |
|------|------|--------|---------|
| Fly.io | VM | 1x 256MB | 3个 VM |
| Fly.io | 存储 | 1GB | 3GB |
| Fly.io | 流量 | ~10GB/月 | 160GB/月 |
| Vercel | 流量 | ~5GB/月 | 100GB/月 |

---

## 🔍 常见问题

### Q: Fly.io 部署失败？

检查日志：
```bash
flyctl logs
```

### Q: 数据库数据丢失？

确保存储卷已挂载：
```bash
flyctl volumes list
```

### Q: 前端无法访问后端 API？

检查 `vercel.json` 中的 `rewrites` 配置，确保后端地址正确。

### Q: 如何查看后端日志？

```bash
flyctl logs
```

---

## 📁 目录结构

```
quant-mc/
├── backend/              # FastAPI 后端
│   ├── app/              # 应用代码
│   ├── Dockerfile        # Docker 构建文件
│   ├── fly.toml          # Fly.io 配置
│   └── requirements.txt  # Python 依赖
├── frontend/             # React 前端
│   ├── src/              # 源代码
│   ├── vercel.json       # Vercel 配置
│   └── package.json      # Node 依赖
├── .github/
│   └── workflows/        # GitHub Actions
│       ├── ci.yml        # CI 流程
│       └── deploy.yml    # 部署流程
└── README.md
```

---

## 🆘 获取帮助

- GitHub Issues: https://github.com/McG61/quant-mc/issues
- Fly.io 文档: https://fly.io/docs/
- Vercel 文档: https://vercel.com/docs
