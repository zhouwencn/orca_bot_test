# 拾账 · Pocket Ledger

一个面向 AI 协作练习的本地个人记账应用。前端使用 Vue 3 和 Vite，后端使用 FastAPI 和 SQLite。账本支持录入、编辑和删除收支流水，按月查看结余和支出构成，以及按类型、分类和关键词筛选明细。

## 本地运行

需要 Node.js 22.12 或更新版本、npm 和 uv。后端使用 Python 3.12，uv 会在缺少该版本时下载它。

从仓库根目录打开两个终端。第一个启动后端。

```bash
cd backend
uv sync --locked
uv run --locked uvicorn app.main:app --reload
```

第二个启动前端。

```bash
cd frontend
npm ci
npm run dev
```

打开 Vite 在终端打印的 `Local` 地址。Vite 从 `127.0.0.1:5173` 开始选择可用端口，并将 `/api` 请求转发到 `127.0.0.1:8000`。API 可通过 [Swagger UI](http://127.0.0.1:8000/docs) 直接调试。若更改后端端口，在启动前端时用 `LEDGER_API_URL` 指向对应地址。

第一次启动时会在 `backend/data/ledger.sqlite3` 创建数据库，并生成当月和上月各 12 条演示流水。之后启动会保留你的修改。需要独立的练习数据时，可以在启动后端前将 `LEDGER_DB_PATH` 设置为一个新的 SQLite 文件路径。

前端生产构建执行 `npm run build`。运行 `npm run preview` 可以在本地预览构建结果，API 仍由后端提供。

在 `backend` 目录执行 `uv run --locked python -m unittest discover -s tests -v` 运行后端测试。测试使用临时账本。

验证「重置筛选」时，先用临时 `LEDGER_DB_PATH` 启动后端，生成独立的演示流水。再在 `frontend` 目录执行 `node --test tests/reset-filters.test.js`。测试在 Node 中渲染实际 Vue 组件。若后端使用独立端口，用 `LEDGER_API_URL` 指定 API 地址，例如 `http://127.0.0.1:18844`。

## 产品规则

- 流水包含名称、日期、类型、分类、金额和可选备注。金额以人民币录入，必须大于 0，最多两位小数。分类须与收入或支出类型匹配。
- 编辑后以保存的字段为准，允许清空备注。删除前需要确认。新增、编辑或删除后，列表和月度统计应反映最新数据。
- 在所选自然月内查询流水。月份包含当月首日和末日。日期从新到旧显示，同一天内按创建顺序最新优先。
- 关键词匹配流水名称和备注，忽略首尾空白。关键词、收支类型和分类可以组合使用。“重置筛选”应恢复当月全部流水。
- 分页显示当前筛选条件下的总笔数。删除使当前页超出总页数时，应回到最后一个有效页。
- 月度结余等于当月收入减去当月支出。支出构成按支出分类汇总，包含当月所有支出，且独立于列表的筛选条件。

## API

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/api/health` | 检查服务状态 |
| `GET` | `/api/categories` | 获取收入和支出分类 |
| `GET` | `/api/summary?month=YYYY-MM` | 获取月度汇总和支出构成 |
| `GET` | `/api/transactions?month=YYYY-MM` | 按月份查询流水，可叠加 `kind`、`category`、`q`、`page` 和 `page_size` |
| `POST` | `/api/transactions` | 新增流水 |
| `PUT` | `/api/transactions/{id}` | 保存编辑后的流水 |
| `DELETE` | `/api/transactions/{id}` | 删除流水 |

写入接口使用 `amount`（元，建议用字符串传递）。读取接口返回 `amount_cents` 或其他以 `_cents` 结尾的整数字段。

## 协作练习

项目刻意保留了一些边界场景中的业务缺陷。可以让一个 AI 以测试人员的身份按产品规则查找问题，用仓库的 Bug 模板提交一条可复现的 Issue。让另一个 AI 只围绕该 Issue 创建修复分支和 PR，再由第三个 AI 根据复现步骤回归并检查相邻功能。PR 模板预留了关联 Issue 和回归结果的位置。
