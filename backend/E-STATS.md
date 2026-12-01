# E 组后端使用说明

本目录使用后端 PR #2 的登录鉴权和数据库连接。启动前请按本目录 README 准备 Python 3.12、已初始化的 PostgreSQL 16、管理员账号和 `backend/.env`。

## 启动和调用

在仓库根目录运行以下 PowerShell 命令。

```powershell
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -e "./backend[test]"
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

用管理员账号调用 `POST /api/v1/auth/login`，将返回的 `access_token` 放到请求头 `Authorization: Bearer <token>`。也可以打开 `http://127.0.0.1:8000/docs`，在 Authorize 中填写 token 后试用。

| GET 路径 | 用途和参数 |
| --- | --- |
| `/api/v1/stats/overview` | 全局有效选课量、未归档课程下有余位的教学班和平均利用率、候补量及全局开关 |
| `/api/v1/stats/hot-courses?limit=10` | 按有效选课记录数排列课程 |
| `/api/v1/stats/enrollment-series?term=2026-FALL&hours=6` | 按学期查询选课和候补晋升次数，五分钟一组。回看范围为 1 至 168 小时 |
| `/api/v1/stats/audit` | 最近 50 条审计事件，以及登记人数与实际有效选课记录的差额和超额班级 |

## 验证

切换到 `backend` 目录，运行 `.\.venv\Scripts\python.exe -m pytest`。配置 `TEST_DATABASE_URL` 后可执行 PostgreSQL 路由测试。接口契约如有修改，可在同一目录运行 `.\.venv\Scripts\python.exe -m app.openapi_contract` 更新快照。
