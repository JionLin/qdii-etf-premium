# QDII ETF 溢价监控（本地）

面向 Johnny（时区 `Asia/Shanghai`）的小型本地应用：查看**场内 QDII ETF**相对实时 IOPV 的溢价/折价，并在交易时段通过飞书自定义机器人推送达标摘要。

溢价率自行计算：`(最新价 - IOPV) / IOPV * 100`，不使用上游自带折溢价字段。

## 功能范围

- 仅场内 QDII ETF（排除 LOF、非 QDII ETF）
- 数据源：东方财富 ETF 行情列表（`f2` 最新价、`f441` IOPV）∩ 天天基金类型（QDII / 海外）
- 连续竞价时段（工作日 09:30–11:30、13:00–15:00）每 5 分钟刷新；其余时间返回最近快照，不频繁请求上游
- 上游失败时保留上一份成功快照，并标记 `stale`
- 飞书通知：溢价率 ≤ 3.0%（含折价）；同一代码每个交易日最多通知一次；挂在快照刷新上，无独立轮询

## 本地运行

```bash
cd <本仓库目录>
python3 -m venv .venv
# Windows:
# .venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt

# 固定端口 18765
uvicorn app.main:app --host 127.0.0.1 --port 18765
```

浏览器打开：[http://127.0.0.1:18765/](http://127.0.0.1:18765/)

**通知要生效：本地服务必须在 A 股连续竞价时段保持运行**（刷新触发评估）。盘后不会调用飞书。

## 飞书自定义机器人

1. 在飞书群 → 设置 → 群机器人 → 添加 **自定义机器人**，复制 Webhook 地址。
2. 复制 `.env.example` 为 `.env`，填入真实地址：

```bash
cp .env.example .env
# 编辑 .env：
# FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/<你的token>
```

3. 未配置或为空时跳过发送，不影响行情接口。
4. **勿提交** `.env` 或真实 webhook；仓库只提供 `.env.example` 占位符。

## 自选（Watchlist）

- 在页面「飞书通知自选」中填写 ETF 代码并保存（本地 `data/watchlist.json`）。
- **留空**：未配置自选 → 对全部达标标的发摘要（不是每只一条）。
- **非空**：仅通知自选中达标且当日尚未推送过的代码（同样合并为一条摘要）。
- 同日后续刷新若出现新的达标代码，会再发一条「仅含新代码」的跟进摘要。

## API

- `GET /api/health` → `{"status":"ok"}`
- `GET /api/qdii-etf/premiums` → `market_open`、`updated_at`、`next_refresh_at`、`stale`、`items[]`
- `GET /api/watchlist` → `{"codes":[...]}`
- `PUT /api/watchlist` → body `{"codes":["513100",...]}`，返回规范化后的 codes

## 测试

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && pytest -q
```

## 冒烟检查

服务启动后：

```bash
curl -sS http://127.0.0.1:18765/api/health
curl -sS http://127.0.0.1:18765/api/qdii-etf/premiums
curl -sS http://127.0.0.1:18765/api/watchlist
```
