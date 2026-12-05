# PaperRadar

个性化智能论文检索、分析与管理平台。第一天版本包含 Vue 3 + Element Plus 前端、FastAPI 后端、SQLite、arXiv/OpenAlex 检索、研究兴趣设置、CNKI 题录手动导入、收藏接口和 DeepSeek 连通性测试。

## 环境
- Windows 10/11
- Python 3.10+（建议 3.11）
- Node.js 20+、npm

## 1. 配置 DeepSeek
在项目根目录执行：
```powershell
Copy-Item .env.example .env
notepad .env
```
把你原项目本地 `.env` 中的 DeepSeek 配置复制到新项目根目录 `.env`。不要把 API Key 发到聊天窗口，也不要提交 `.env` 到 Git。

```dotenv
LLM_BACKEND=openai
LLM_MODEL=deepseek-flash
LLM_BASE_URL=https://api.deepseek.com
LLM_API_KEY=你的本地密钥
OPENALEX_MAILTO=
```
如果原项目使用的模型名不同，请沿用你本机实际可用的模型名。

## 2. 启动后端
在项目根目录打开 PowerShell：
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
python backend/init_db.py
uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```
如果激活虚拟环境被策略拦截：
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```
- 后端 http://127.0.0.1:8000
- Swagger http://127.0.0.1:8000/docs
- 健康检查 http://127.0.0.1:8000/api/v1/health

## 3. 启动前端
另开一个 PowerShell：
```powershell
cd frontend
npm install
npm run dev
```
浏览器打开 http://127.0.0.1:5173

## 4. Day 1 验收
1. 首页能正常打开。
2. `/api/v1/health` 返回 `status: ok`。
3. 研究兴趣可保存并在刷新后保留。
4. 输入 `large language model`，检索 arXiv 或 OpenAlex，网络正常时显示论文。
5. 通过 Swagger 调用 `POST /api/v1/papers/import/cnki` 可导入知网题录。
6. 收藏接口可新增、查询、删除。
7. 配置 DeepSeek 后调用 `POST /api/v1/ai/test` 可测试连接。

## 数据源说明
arXiv 使用官方 Atom API；OpenAlex 使用公开 Works API。CNKI 第一版采用用户手动导入题录/链接，不自动登录、不绕过验证码、不抓取受限全文。若后续获得知网正式授权 API，可在 `backend/app/services/sources/cnki_import.py` 扩展。arXiv 预印本不应自动标记为同行评审论文。第一版不下载或存储版权受限全文。

## Day 2 检索

- 在「论文发现」选择 7 天、30 天、90 天或不限时间，再搜索关键词，或者点击「按已保存的研究兴趣检索」。后端按标题、摘要和领域标签对候选论文评分，排除未来日期及无效题录，并按 DOI 或论文 ID 合并重复结果。
- 页面一次获取每个在线来源最多 50 条候选结果，按合并后的快照每页显示 10 篇。通过 API 检索可选传入 `page`、`page_size` 和 `date_range`。省略 `query` 时，使用已保存的领域和关键词。
- 点击「导入知网题录」可手动录入元数据。题录录入后可通过「知网题录」来源检索。未填写日期的知网题录只出现在不限时间的结果中。

## Day 3 为你发现

打开论文发现页或保存研究兴趣后，页面会按已保存的领域、关键词和时间范围查找论文。结果区会显示本次检索词，论文卡片会标注匹配发生在标题还是摘要。

## Day 4 论文详情

点击检索结果或论文库中的标题即可打开详情，阅读完整摘要并查看作者、日期、来源和 DOI。题录提供原文或 PDF 链接时，可直接打开对应页面。返回列表后可以继续浏览原先的结果和分页。

## Day 5–8 阅读、收藏、推荐与对比

- 详情页可生成基于标题和摘要的结构化 DeepSeek 解读，已生成的报告会保存到 SQLite。摘要缺失时需要补充题录。实验数据和局限以原文为准。
- 我的论文库支持收藏、未读／阅读中／已读筛选、个人笔记，以及对 2–3 篇有摘要的论文进行 AI 对比。
- 个性化推荐对已经收录且符合日期范围的论文排序。默认使用关键词。安装 `backend/requirements-semantic.txt` 并配置 `PAPERRADAR_SEMANTIC=1` 后可启用 BGE-M3 和 ChromaDB。首次使用会下载模型并构建本地向量索引。模型或索引不可用时，页面会显示关键词模式。

## 验证与本地 Docker 部署

```powershell
# 从项目根目录运行
Push-Location backend
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
Pop-Location
npm --prefix frontend run build

docker build -t paperradar .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 -v paperradar-data:/app/data paperradar
```

Docker 启动后访问 http://127.0.0.1:8000。语义版使用 `docker build --build-arg ENABLE_SEMANTIC=1 -t paperradar .`，并在 `.env` 启用语义检索。容器接收环境变量，项目的 `.env` 不进入构建镜像。

本项目默认使用本机 demo 用户，无登录鉴权，不应直接暴露到公网。
