# 台股日資料庫：從 yfinance 抓資料到 SQLite 建檔

用 Python 下載台積電（2330.TW）與台灣加權指數（^TWII）的每日股價，經 pandas 清理後，存進一個有主鍵、外鍵和檢查條件的 SQLite 資料庫。

專案介紹頁：https://jeremy93tnt-crypto.github.io/tw-stock-sqlite/ （走勢圖、資料表設計與資料庫擋下錯誤資料的實例）

## 做了什麼

1. **下載股價**：用 yfinance 下載 2020 到 2025 年的日資料，價格採還原權息後的數字。
2. **清理資料**：代號統一轉大寫，日期轉成 `YYYY-MM-DD`，價格取到小數兩位，沒有收盤價的列刪掉，成交量缺值存成 NULL。
3. **設計資料表**：拆成標的主檔 `tickers` 和每日股價 `daily_prices`。
   - 複合主鍵 `(ticker, trade_date)`：同一檔同一天只能有一筆
   - 外鍵連動更新與刪除：主檔改代號或刪除時，股價表跟著改或刪
   - `CHECK`：日期只收 `YYYY-MM-DD`，資產類型只能是 INDEX、STOCK 或 ETF
4. **寫入資料庫**：參數化 `INSERT … ON CONFLICT DO UPDATE`，重跑程式不會產生重複資料。
5. **查詢與維護**：WHERE、GROUP BY、子查詢、JOIN，建立 `v_prices` 檢視表；刪除前先用 `COUNT(*)` 確認筆數，最後保留 2025 年 2 月以後的資料。
6. **建立索引**：為交易日建立索引，用 `EXPLAIN QUERY PLAN` 比對有無索引時的執行方式。
7. **唯讀檢查**：用 SQLAlchemy 以唯讀模式列出資料表、欄位、主鍵與外鍵。

程式裡也放了幾個一定會失敗的操作（代號不在主檔、日期格式錯誤、唯讀連線建表），確認資料庫會擋下錯誤資料。

## 執行方式

```bash
pip install -r requirements.txt
python tw_stock_sqlite.py
```

需要網路連線下載股價。執行後會在 `data/` 產生：

- `04-stock_data.db`：正式資料庫（倉庫裡已附上一份執行結果）
- `demo_to_sql.db`：第 2 章示範用的暫存資料庫

程式用 `#%%` 分段，也可以在 VS Code 或 Spyder 裡逐段執行。

## 資料庫內容

| 資料表 | 筆數 | 說明 |
|---|---|---|
| `tickers` | 2 | 代號、中文名稱、資產類型、交易所、幣別 |
| `daily_prices` | 455 | 2025-02-03 到 2025-12-31 的開高低收與成交量 |
| `v_prices`（檢視表） | 455 | 股價接上中文名稱 |

## 使用工具

Python 3、yfinance、pandas、SQLite（sqlite3）、SQLAlchemy

## 說明

東吳大學研究所「金融大數據」課程實作，依課堂範例實作並改寫。股價資料來自 Yahoo Finance，僅供學習使用。
