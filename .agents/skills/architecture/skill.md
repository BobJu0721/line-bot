# 架構設計文件（ADD）：LINE Bot 智慧股票聊天助手

---

## 一、文件基本資訊

| 欄位     | 說明                                          |
| -------- | --------------------------------------------- |
| 文件標題 | LINE Bot 智慧股票聊天助手 — 架構設計文件       |
| 版本號   | v1.1                                          |
| 作者     | Dev                                           |
| 審閱者   | —                                             |
| 建立日期 | 2026-04-29                                    |
| 最後更新 | 2026-04-29                                    |
| 狀態     | 草稿                                          |
| 關聯文件 | PRD v1.1（`.agents/skills/prd/skill.md`）      |

---

## 二、背景與動機（Context & Motivation）

### 現況描述

本專案為全新開發，目前無既有系統。需從零建立一個 LINE Bot 後端服務，整合 AI 聊天與股價查詢功能。

### 問題與挑戰

- 需同時整合三個外部服務（LINE Messaging API、Gemini API、股價資料來源），各有不同的通訊模式與失敗情境。
- LINE Webhook 要求快速回應 HTTP 200，但 Gemini API 回應時間較長，須以非同步方式處理。
- 使用者訊息需先經過意圖判斷（股價查詢 vs. AI 聊天 vs. 指令），再路由至對應處理邏輯。

### 設計目標

1. 建立清晰的分層架構，將 LINE 介面、AI 聊天、股價查詢解耦為獨立模組。
2. 所有外部 API 呼叫使用 async，確保高併發下不阻塞。
3. 提供統一的錯誤處理與降級機制。
4. 架構可擴展，未來新增工具（如匯率查詢）只需新增模組，不影響核心流程。
5. 使用 SQLite 持久化對話紀錄，服務重啟後上下文不遺失。

### 不在此次範圍內

- 容器化與 K8s 編排
- CI/CD 流水線自動化

---

## 三、架構目標與非目標（Goals & Non-Goals）

| 類型   | 說明                                                              |
| ------ | ----------------------------------------------------------------- |
| 目標   | Webhook 回應 < 1 秒；AI 端到端延遲 < 5 秒；股價查詢延遲 < 3 秒   |
| 目標   | 單一進程部署即可運行，適合個人專案與免費雲端平台                    |
| 目標   | 模組化設計，新增工具型功能無需修改核心路由邏輯                      |
| 目標   | 所有敏感資訊透過環境變數管理                                       |
| 非目標 | 不做微服務拆分                                                     |
| 非目標 | 不做水平自動擴縮容                                                 |
| 非目標 | 不建置監控儀表板（Grafana / Prometheus）                           |

---

## 四、架構概覽（Architecture Overview）

### 系統邊界圖（Context Diagram）

```mermaid
flowchart TB
    USER([LINE 使用者]) -->|傳送訊息| LINE_PLATFORM[LINE Platform]
    LINE_PLATFORM -->|Webhook POST| APP[FastAPI 後端服務]
    APP -->|Reply API| LINE_PLATFORM
    LINE_PLATFORM -->|回覆訊息| USER

    APP -->|Chat Request| GEMINI[Google Gemini 2.5 Flash Lite API]
    GEMINI -->|AI Response| APP

    APP -->|Stock Query| TWSTOCK[twstock / 證交所公開資料]
    TWSTOCK -->|Stock Data| APP

    APP -->|讀寫對話紀錄| SQLITE[(SQLite)]
```

### 主要組件

| 組件                  | 職責                                             |
| --------------------- | ------------------------------------------------ |
| **Webhook Handler**   | 接收 LINE Webhook、驗證簽章、回傳 HTTP 200       |
| **Message Router**    | 解析使用者訊息，判斷意圖並路由至對應 Service      |
| **AI Chat Service**   | 管理對話上下文、呼叫 Gemini API、格式化回覆       |
| **Stock Service**     | 解析股票代號/名稱、呼叫 twstock、格式化股價回覆   |
| **LINE Reply Client** | 封裝 LINE Messaging API 回覆邏輯                 |
| **Database**          | 封裝 SQLite 連線與 CRUD 操作，管理對話紀錄持久化  |
| **Config**            | 集中管理環境變數與應用設定                        |

### 資料流向（Request Lifecycle）

```mermaid
sequenceDiagram
    participant U as LINE 使用者
    participant L as LINE Platform
    participant W as Webhook Handler
    participant R as Message Router
    participant S as Stock Service
    participant A as AI Chat Service
    participant DB as SQLite
    participant G as Gemini API

    U->>L: 傳送文字訊息
    L->>W: POST /callback (Webhook)
    W->>W: 驗證 X-Line-Signature
    W-->>L: HTTP 200 OK
    W->>R: 傳遞 Message Event

    alt 股價查詢指令
        R->>S: 查詢股價(stock_code)
        S->>S: twstock.realtime.get()
        S-->>R: 格式化股價文字
    else 清除對話指令
        R->>DB: DELETE FROM conversations WHERE user_id=?
        DB-->>R: 刪除筆數
        R-->>R: 產生清除確認訊息
    else 幫助指令
        R-->>R: 產生幫助訊息
    else 一般聊天
        R->>A: chat(user_id, message)
        A->>DB: 查詢最近 N 輪對話紀錄
        DB-->>A: 歷史對話列表
        A->>A: 組裝 system prompt + history
        A->>G: generateContent(prompt)
        G-->>A: AI response
        A->>DB: 儲存 user 訊息 + model 回覆
        A-->>R: 格式化回覆文字
    end

    R->>L: Reply Message API
    L->>U: 回覆訊息
```

---

## 五、技術選型（Technology Stack）

| 層次         | 技術選擇                  | 選擇理由                                           | 被淘汰的替代方案       |
| ------------ | ------------------------- | -------------------------------------------------- | ---------------------- |
| 後端框架     | FastAPI (Python 3.11+)    | 原生 async 支援、自動 API 文件、開發速度快          | Flask、Django           |
| AI 模型 SDK  | google-genai              | Google 官方 SDK，直接支援 Gemini 2.5 Flash Lite     | REST 直接呼叫           |
| LINE SDK     | line-bot-sdk v3           | 官方 Python SDK，含簽章驗證與 async 支援            | 手動 HTTP 實作          |
| 資料庫       | aiosqlite + SQLite 3      | 原生 async、零部署配置、Python 內建支援              | Redis、PostgreSQL       |
| 股價資料     | twstock                   | 專為台股設計、輕量、免費                            | yfinance（作為備選）    |
| HTTP Client  | httpx (async)             | 原生 async、效能優於 requests                       | aiohttp、requests       |
| 環境變數     | python-dotenv + pydantic-settings | 型別安全、自動驗證                          | os.environ 直接讀取     |
| 部署平台     | Render / Railway          | 免費方案支援 HTTPS、部署簡便                        | GCP Cloud Run           |

---

## 六、詳細架構設計（Detailed Design）

### 6.1 專案目錄結構

```
line-bot-stock/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app 入口
│   ├── config.py             # 環境變數與設定
│   ├── webhook.py            # LINE Webhook handler
│   ├── router.py             # 訊息意圖路由
│   ├── database.py           # SQLite 連線與 CRUD 操作
│   ├── services/
│   │   ├── __init__.py
│   │   ├── ai_chat.py        # Gemini AI 聊天 Service
│   │   ├── stock.py          # 股價查詢 Service
│   │   └── line_reply.py     # LINE 回覆封裝
│   └── utils/
│       ├── __init__.py
│       └── formatters.py     # 訊息格式化工具
├── data/                     # SQLite 資料庫檔案目錄（納入 .gitignore）
│   └── .gitkeep
├── .env.example              # 環境變數範本
├── requirements.txt
└── README.md
```

### 6.2 組件設計（Component Design）

#### Webhook Handler (`webhook.py`)

- **職責**：接收 LINE Webhook POST、驗證簽章、解析事件
- **介面**：`POST /callback`
- **內部邏輯**：
  1. 從 Header 取得 `X-Line-Signature`
  2. 使用 `line-bot-sdk` 的 `WebhookParser` 驗證與解析
  3. 立即回傳 HTTP 200
  4. 以 `asyncio.create_task()` 非同步處理訊息（避免阻塞 Webhook 回應）
- **依賴**：Message Router、LINE Reply Client

#### Message Router (`router.py`)

- **職責**：判斷使用者訊息意圖，路由至對應 Service
- **內部邏輯**：
  1. 正則匹配 `^(股價|查詢|stock)\s+(.+)$` → Stock Service
  2. 匹配 `^(幫助|help|/help)$` → 回傳幫助訊息
  3. 匹配 `^(清除對話|重置|/reset)$` → Database 清除該使用者對話紀錄
  4. 其餘文字 → AI Chat Service
- **依賴**：AI Chat Service、Stock Service、Database

#### AI Chat Service (`services/ai_chat.py`)

- **職責**：管理每位使用者的對話上下文、呼叫 Gemini API
- **內部邏輯**：
  1. 透過 Database 模組查詢該 user_id 最近 N 輪對話紀錄
  2. 上下文視窗限制為最近 N 輪（預設 10 輪），透過 SQL `ORDER BY created_at DESC LIMIT N` 實現
  3. 組裝 system prompt + history + 當前訊息，送往 Gemini API
  4. 將使用者訊息與 AI 回覆透過 Database 模組寫入 SQLite
  5. 設定 timeout = 10 秒，超時回傳降級訊息
- **依賴**：google-genai SDK、Database

#### Stock Service (`services/stock.py`)

- **職責**：查詢台灣股票即時報價
- **內部邏輯**：
  1. 接收代號（如 `2330`）或名稱（如 `台積電`）
  2. 若為名稱，透過 `twstock.codes` 反查代號
  3. 呼叫 `twstock.realtime.get(code)` 取得即時資料
  4. 格式化為 PRD 定義的訊息模板
  5. 非交易時段回傳最近收盤資訊並標註
- **依賴**：twstock 套件

#### LINE Reply Client (`services/line_reply.py`)

- **職責**：封裝 LINE Messaging API 回覆邏輯
- **介面**：`async reply_text(reply_token, text)`
- **依賴**：line-bot-sdk

#### Database (`database.py`)

- **職責**：封裝 SQLite 連線管理與對話紀錄 CRUD 操作
- **介面**：
  - `async init_db()` — 建立資料表與索引（應用啟動時呼叫）
  - `async save_message(user_id, role, content)` — 儲存單則對話
  - `async get_history(user_id, limit)` — 取得最近 N 輪對話
  - `async delete_history(user_id)` — 清除指定使用者的對話紀錄
  - `async cleanup_expired(days)` — 清理超過指定天數的歷史紀錄
- **內部邏輯**：
  1. 使用 `aiosqlite` 實現 async 存取，避免阻塞事件迴圈
  2. 應用啟動時執行 `CREATE TABLE IF NOT EXISTS` 確保資料表存在
  3. 啟用 WAL 模式（`PRAGMA journal_mode=WAL`）提升併發讀寫效能
  4. 資料庫檔案路徑透過 `config.py` 設定，預設為 `data/conversations.db`
- **依賴**：aiosqlite

### 6.3 API 設計

本系統僅暴露一個 HTTP 端點供 LINE Platform 呼叫：

| Method | Path        | 說明                       | 認證方式              |
| ------ | ----------- | -------------------------- | --------------------- |
| POST   | `/callback` | LINE Webhook 接收端點       | X-Line-Signature 驗證 |
| GET    | `/health`   | 健康檢查（部署平台用）      | 無                    |

### 6.4 資料模型

使用 SQLite 資料庫儲存對話紀錄，資料表結構如下：

```sql
-- 對話紀錄資料表
CREATE TABLE IF NOT EXISTS conversations (
    id         INTEGER   PRIMARY KEY AUTOINCREMENT,
    user_id    TEXT      NOT NULL,
    role       TEXT      NOT NULL CHECK (role IN ('user', 'model')),
    content    TEXT      NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 索引：加速按使用者查詢
CREATE INDEX IF NOT EXISTS idx_conversations_user_id
    ON conversations (user_id);

-- 索引：加速過期資料清理
CREATE INDEX IF NOT EXISTS idx_conversations_created_at
    ON conversations (created_at);
```

**常用查詢模式：**

```python
# 取得最近 N 輪對話（依時間正序回傳，便於組裝 Gemini prompt）
async def get_history(user_id: str, limit: int = 10) -> list[dict]:
    sql = """
        SELECT role, content, created_at
        FROM conversations
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
    """
    # 查詢後反轉為正序
    rows = await db.execute_fetchall(sql, (user_id, limit))
    return list(reversed(rows))
```

---

## 七、跨切面關注點（Cross-Cutting Concerns）

### 7.1 安全性

| 威脅                    | 防禦措施                                          |
| ----------------------- | ------------------------------------------------- |
| 偽造 Webhook 請求       | 驗證 `X-Line-Signature`（HMAC-SHA256）            |
| API 金鑰洩漏            | 環境變數管理、`.env` 加入 `.gitignore`            |
| 惡意高頻請求            | 依賴 LINE Platform 本身的 rate limiting            |
| 對話資料外洩            | `.db` 檔案納入 `.gitignore`；部署環境限制檔案存取權限 |

### 7.2 效能

- **非同步處理**：Webhook 收到請求後立即回 200，訊息處理以 `asyncio.create_task()` 背景執行
- **async HTTP**：所有外部 API 呼叫使用 `httpx.AsyncClient` 或 SDK 的 async 方法
- **async DB**：使用 `aiosqlite` 非同步存取 SQLite，避免阻塞事件迴圈
- **WAL 模式**：啟用 SQLite WAL journal mode，提升併發讀寫效能
- **上下文截斷**：限制對話歷史長度（SQL LIMIT），避免 Gemini API 的 token 用量暴增

### 7.3 可用性與容錯

| 失敗情境              | 降級策略                                      |
| --------------------- | --------------------------------------------- |
| Gemini API 逾時/錯誤  | 回覆「AI 暫時無法回應，請稍後再試 ⏳」          |
| twstock 查詢失敗      | 嘗試 yfinance 備援；若仍失敗回覆錯誤提示       |
| LINE Reply API 失敗   | 記錄錯誤日誌，不重試（reply_token 有時效性）    |
| SQLite 讀寫失敗       | 記錄錯誤日誌；聊天功能降級為無上下文模式回覆    |

### 7.4 可觀測性

- **日誌**：使用 Python `logging` 模組，結構化輸出（JSON 格式）
- **關鍵日誌點**：Webhook 收到事件、意圖路由結果、外部 API 呼叫結果與延遲、錯誤詳情
- **健康檢查**：`GET /health` 回傳服務狀態

### 7.5 部署

- **部署方式**：Git push 觸發 Render / Railway 自動部署
- **環境變數**：在平台 Dashboard 中設定，不存入版本控制
- **啟動指令**：`uvicorn app.main:app --host 0.0.0.0 --port $PORT`

---

## 八、架構決策記錄（ADR）

### ADR-001：選擇 FastAPI 作為後端框架

**日期**：2026-04-29  
**狀態**：已接受

**背景**：需要一個支援 async 的 Python Web 框架處理 LINE Webhook 與多個外部 API 呼叫。

**決策**：採用 FastAPI。

**理由**：
- 原生 async/await 支援，適合 I/O 密集型場景
- 自動產生 OpenAPI 文件，方便除錯
- 相較 Flask 效能更好；相較 Django 更輕量
- 團隊已有 FastAPI 使用經驗

**後果**：
- (+) 高效處理併發 Webhook 請求
- (-) 相較 Flask 社群資源稍少，但已足夠成熟

---

### ADR-002：對話上下文使用 SQLite 持久化儲存

**日期**：2026-04-29  
**狀態**：已接受（取代原記憶體儲存方案）

**背景**：PRD v1.1 要求 Bot 使用 SQLite 持久化儲存對話紀錄，服務重啟後上下文不遺失。

**決策**：使用 SQLite + aiosqlite 儲存對話歷史。

**理由**：
- Python 內建 `sqlite3`，無需額外安裝資料庫伺服器，部署零配置
- `aiosqlite` 提供 async 介面，與 FastAPI 的 async 架構一致
- SQLite 檔案型資料庫適合單進程部署，效能足夠 MVP 階段
- 上下文查詢透過 SQL LIMIT 實現，邏輯清晰
- 使用者可隨時清除紀錄，符合隱私法規精神

**後果**：
- (+) 服務重啟後對話上下文不遺失
- (+) 支援對話紀錄清除與過期自動清理
- (+) 零外部依賴（無需 Redis / PostgreSQL 伺服器）
- (-) 不支援多進程併發寫入（但 MVP 階段為單進程）
- (-) 需額外處理資料庫檔案備份與安全性

---

### ADR-003：選擇 twstock 作為主要股價資料來源

**日期**：2026-04-29  
**狀態**：已接受

**背景**：需取得台灣上市櫃股票即時報價。

**決策**：以 twstock 為主要資料來源，yfinance 作為備援。

**理由**：
- twstock 專為台股設計，代號與名稱對應完善
- 資料來源為證交所公開資料，合法合規
- yfinance 支援國際市場，可作為未來擴展備選

**後果**：
- (+) 台股查詢體驗最佳
- (-) twstock 為社群維護，穩定性需持續關注

---

## 九、相依關係與整合（Dependencies & Integrations）

| 外部服務                     | 整合方式      | Rate Limit                    | SLA         |
| ---------------------------- | ------------- | ----------------------------- | ----------- |
| LINE Messaging API           | Webhook (被動) + REST (主動回覆) | 依方案而異               | 99.9%       |
| Google Gemini 2.5 Flash Lite | REST API (async) | 免費方案有 RPM 限制       | 依 Google   |
| 證交所公開資料（via twstock） | HTTP 爬取     | 每 5 秒 ≤ 3 次               | 非 SLA 保證 |

---

## 十、遷移計畫（Migration Plan）

本專案為全新開發，無遷移需求。

未來若需升級：
- **SQLite → PostgreSQL**：當使用者量增長或需多進程部署時，將 SQLite 遷移至 PostgreSQL；因 Database 模組已封裝 CRUD 介面，僅需替換底層實作
- **單體 → 微服務**：將 AI Chat / Stock 拆為獨立服務，透過訊息佇列通訊

---

## 十一、風險與未解問題（Risks & Open Questions）

| #  | 風險 / 問題描述                                    | 嚴重度 | 因應策略                                    | 狀態   |
|----|----------------------------------------------------|--------|---------------------------------------------|--------|
| 1  | Gemini API 延遲 > 5 秒導致使用者體驗差             | 高     | 設定 10 秒 timeout + 降級訊息               | 已規劃 |
| 2  | twstock 證交所封鎖 IP                              | 中     | 自動 fallback 至 yfinance                   | 已規劃 |
| 3  | SQLite 資料庫檔案損毀導致對話紀錄遺失          | 中     | 啟用 WAL 模式；定期備份 `.db` 檔案          | 已規劃 |
| 4  | SQLite 在高併發下寫入效能不足                   | 低     | MVP 階段足夠；未來可遷移至 PostgreSQL     | 已接受 |
| 5  | Render 免費方案冷啟動延遲（首次請求 ~30 秒）        | 中     | 設定 health check keep-alive 或升級方案      | 待確認 |
| 6  | 對話資料外洩風險（SQLite 無內建加密）            | 低     | `.db` 納入 `.gitignore`；評估 SQLCipher 加密  | 待確認 |

---

## 十二、詞彙表（Glossary）

| 術語            | 定義                                                    |
| --------------- | ------------------------------------------------------- |
| Webhook         | 伺服器端被動接收外部平台推送的 HTTP POST 請求            |
| Reply Token     | LINE 平台核發的一次性 token，用於回覆特定訊息事件        |
| System Prompt   | 送給 AI 模型的系統層級指令，定義 Bot 的角色與行為        |
| Context Window  | AI 模型能處理的最大 token 數量（對話歷史上限）           |
| Graceful Degradation | 當部分功能失效時，系統仍提供有限但可用的服務        |
| twstock         | 台灣股市資料擷取 Python 套件，資料來源為證交所公開資料    |
| SQLite          | 輕量級檔案型關聯式資料庫，Python 內建支援                |
| aiosqlite       | SQLite 的 async 封裝套件，提供非同步 I/O 介面           |
| WAL             | Write-Ahead Logging，SQLite 的日誌模式，允許併發讀寫   |
