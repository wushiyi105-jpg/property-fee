# 页面与接口

## 七页

| 页面 | 路径 | 用途 |
| --- | --- | --- |
| 总览 | `/`、`/workbench` | 统计、入口与处理流程 |
| 录入 | `/intake` | 粘贴案例 JSON，校验出草稿或调用模型 |
| 报告 | `/reports-page` | 按更新时间列出说明与状态 |
| 模型助手 | `/agent` | 载入样例，走 tool-or-final 并留痕 |
| 设置 | `/settings` | BYOK 地址、模型名、Key，只回末四位 |
| 可靠性 | `/about` | 20 项门禁与使用边界 |
| 详情 | `/reports/{id}/page` | 构成分项、疑点、逐项说明、工具取证、门禁 |

桌面 1440 宽与移动 390 宽同源；`/static/app.css` 提供响应式布局。截图见
`docs/screenshots/` 的 9 张：`01-home` 至 `09-agent-mobile`，其中 `05-detail` 实拍工具轨迹与两个 64 位 SHA。

## 接口

- `POST /intake`：输入校验，返回 `model_pending` 草稿。
- `POST /reports`：测算 → 模型 → 20 门禁 → 成稿。
- `POST /agent/reports`：模型按 tool-or-final 最多 5 步，先取证后终稿。
- `GET /reports`、`GET /reports/{id}`、`GET /reports/{id}/page`、`GET /reports/{id}/sheet`。
- `POST /reports/{id}/edits`、`POST /reports/{id}/confirm`：改稿升版、确认前重放工具与重跑门禁。
- `GET/POST /api/settings`、`POST /api/settings/clear`、`POST /api/settings/probe`。
- `GET /sample-case`、`GET /healthz`。

## CLI

`intake`、`run`、`agent`、`show`、`export`、`revise`、`confirm`、`confirm-agent-plan`、`history`、`doctor`；
`settings show|set|clear|probe`。
