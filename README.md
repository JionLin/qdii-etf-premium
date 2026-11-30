# QDII ETF 溢价监控（本地）

面向 Johnny（时区 `Asia/Shanghai`）的小型本地应用：查看**场内 QDII ETF**相对实时 IOPV 的溢价/折价。

溢价率自行计算：`(最新价 - IOPV) / IOPV * 100`，不使用上游自带折溢价字段。

## 功能范围

- 仅场内 QDII ETF（排除 LOF、非 QDII ETF）
- 数据源：东方财富 ETF 行情列表（`f2` 最新价、`f441` IOPV）∩ 天天基金类型（QDII / 海外）
- 连续竞价时段（工作日 09:30–11:30、13:00–15:00）每 5 分钟刷新；其余时间返回最近快照，不频繁请求上游
- 上游失败时保留上一份成功快照，并标记 `stale`

## 本地运行

```bash
cd <本仓库目录>
python -m venv .venv
# Windows:
# .venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt

# 固定端口 18765
uvicorn app.main:app --host 127.0.0.1 --port 18765
```

浏览器打开：[http://127.0.0.1:18765/](http://127.0.0.1:18765/)

## API

- `GET /api/health` → `{"status":"ok"}`
- `GET /api/qdii-etf/premiums` → `market_open`、`updated_at`、`next_refresh_at`、`stale`、`items[]`
  - `items` 字段：`code`、`name`、`price`、`change_percent`、`iopv`、`premium_percent`、`turnover`、`quote_time`

## 测试

```bash
python -m pytest -q
```

## 冒烟检查

服务启动后：

```bash
curl -sS http://127.0.0.1:18765/api/health
curl -sS http://127.0.0.1:18765/api/qdii-etf/premiums
```
