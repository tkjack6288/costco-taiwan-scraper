# Costco 台灣商品爬蟲系統

自動抓取 Costco 台灣網站 (costco.com.tw) 的所有商品資訊及圖片連結，存入 PostgreSQL 資料庫。

## 功能特點

- 自動爬取 Costco 台灣網站所有商品
- 抓取商品名稱、價格、描述、規格、圖片等資訊
- 使用 Playwright + playwright-stealth 反偵測
- 每日自動排程執行
- 支援斷點續爬和錯誤重試

## 技術架構

- **Python 3.11+**
- **Playwright**: 無頭瀏覽器自動化
- **playwright-stealth**: 反偵測
- **SQLAlchemy**: ORM
- **PostgreSQL**: 資料庫
- **APScheduler**: 排程

## 安裝

### 1. 建立虛擬環境

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows
```

### 2. 安裝依賴

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. 設定環境變數

```bash
cp .env.example .env
# 編輯 .env 設定資料庫連線等參數
```

### 4. 建立資料庫

確保 PostgreSQL 已安裝並運行，然後建立資料庫：

```sql
CREATE DATABASE costco_scraper;
```

## 使用方式

### 測試單一商品抓取

```bash
python main.py --test
```

### 執行一次完整抓取

```bash
python main.py --run-once
```

### 啟動排程服務

```bash
python main.py
```

預設每天凌晨 3:00 執行，可在 `.env` 中調整。

## 資料庫結構

### products 表

| 欄位 | 類型 | 說明 |
|------|------|------|
| id | SERIAL | 主鍵 |
| sku | VARCHAR(50) | 商品編號 (唯一) |
| name | VARCHAR(500) | 商品名稱 |
| price | DECIMAL(10,2) | 價格 |
| original_price | DECIMAL(10,2) | 原價 |
| description | TEXT | 商品描述 |
| specifications | JSONB | 商品規格 |
| category | VARCHAR(200) | 分類 |
| subcategory | VARCHAR(200) | 子分類 |
| image_url | VARCHAR(1000) | 主圖連結 |
| image_urls | JSONB | 所有圖片連結 |
| product_url | VARCHAR(1000) | 商品頁面連結 |
| in_stock | BOOLEAN | 是否有庫存 |
| created_at | TIMESTAMP | 首次抓取時間 |
| updated_at | TIMESTAMP | 最後更新時間 |

### scrape_logs 表

| 欄位 | 類型 | 說明 |
|------|------|------|
| id | SERIAL | 主鍵 |
| started_at | TIMESTAMP | 開始時間 |
| finished_at | TIMESTAMP | 結束時間 |
| total_products | INTEGER | 抓取商品數 |
| new_products | INTEGER | 新增商品數 |
| updated_products | INTEGER | 更新商品數 |
| status | VARCHAR(20) | 狀態 |
| error_message | TEXT | 錯誤訊息 |

## 注意事項

- 本專案僅供個人研究使用
- 請遵守 Costco 網站服務條款
- 建議設定合理的爬取間隔，避免對網站造成負擔

## 授權

MIT License
