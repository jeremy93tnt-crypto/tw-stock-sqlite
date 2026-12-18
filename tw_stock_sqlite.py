
 
#ch1
 
import os               # 建立資料夾
import sqlite3          # Python 內建的輕量資料庫，整個資料庫就是一個檔案
import pandas as pd     # 處理表格資料 (DataFrame)
import yfinance as yf   # 從 Yahoo Finance 下載股價
#%% -------------------------分隔線-------------------------
 
tickers = ["^TWII", "2330.tw"]
# 加權指數、台積電 (大小寫不拘)
tickers = [ticker.upper() for ticker in tickers]   
# 統一轉大寫 → '2330.TW'，避免 '2330.tw' 與 '2330.TW' 被當成兩檔
 
start = "2020-01-01"   # 含當天
end = "2026-01-01"     # 「不含」當天，所以最後一筆最晚是 2025-12-31 (若當天有開盤)
 
frames = []
# 先準備一個空清單，放每檔標的下載回來的表格

for ticker in tickers:
    # 下載單一標的的日資料：
    #   auto_adjust=True：Open、High、Low、Close 都會是「還原除權息後」的調整價，
    #                     不會另外多出一欄 Adj Close (yfinance 目前版本預設就是 True)
    #   multi_level_index=False：欄位維持單層 (Open、High ...)，不要變成雙層欄位
    #   progress=False：不顯示下載進度條
    df = yf.download(ticker,
                        start=start,
                        end=end,
                        auto_adjust=True,
                        multi_level_index=False,
                        progress=False)
    df.insert(0, "Ticker", ticker)    
    # 在最左邊新增一欄，標明這些資料屬於哪一檔
    frames.append(df)
 
raw = pd.concat(frames)
# 把兩檔上下接成一張長表
raw.head()

#%% -------------------------分隔線-------------------------
# 1) 只留下需要的欄位：
stock_df = raw[["Ticker", "Open", "High", "Low", "Close", "Volume"]].copy()
 
# 2) 日期原本是「索引」，
#    reset_index() 把它變成一般欄位 "Date"
stock_df = stock_df.rename_axis("Date").reset_index()
# rename_axis 先確保索引叫 "Date"，
# 避免不同版本索引名稱不同而找不到欄位
 
# 3) 日期轉成 'YYYY-MM-DD' 文字，
#    價格取到小數 2 位
stock_df["Date"] = pd.to_datetime(stock_df["Date"]).dt.strftime("%Y-%m-%d")
price_cols = ["Open", "High", "Low", "Close"]
stock_df[price_cols] = stock_df[price_cols].round(2)
 
# 4) 只排除「沒有收盤價」的列；
#    成交量缺值先保留，
#    之後存成資料庫的 NULL
stock_df = stock_df.dropna(subset=["Close"])
 
print(stock_df.groupby("Ticker").size())   # 兩檔各有幾筆資料
if stock_df.empty:
    print("提醒：沒有下載到資料，請檢查網路連線或股票代號")
 
stock_df.head()
 
 
 
 
#ch2
 
 
 
 
#%% -------------------------分隔線-------------------------
db_dir = "data"
demo_db = f"{db_dir}/demo_to_sql.db"   # 示範用的暫時資料庫 (與正式資料庫分開)
os.makedirs(db_dir, exist_ok=True)     # 資料夾不存在就建立；已存在也不會報錯
 
conn = sqlite3.connect(demo_db)        # 檔案不存在會自動建立一個新的資料庫
stock_df.to_sql(
    "raw_prices",                      # 資料表名稱
    conn,                              # 資料庫連線
    if_exists="replace",               # 表已存在就先刪掉重建 (整份覆蓋)
    index=False,                       # 不要把 DataFrame 左邊的 0,1,2... 也存成一欄
    )
conn.close()                           
# 用完關閉連線
print("已寫入 raw_prices 資料表")
#%% -------------------------分隔線-------------------------
conn = sqlite3.connect(demo_db)
pd.read_sql_query("SELECT * FROM raw_prices LIMIT 3", conn)
#%% -------------------------分隔線-------------------------
conn.close()
#%% -------------------------分隔線-------------------------


from contextlib import closing
 
with closing(sqlite3.connect(demo_db)) as conn:   # 離開時自動 close()
    with conn:                                    # 離開時自動 commit()
        stock_df.to_sql("raw_prices",
                        conn,
                        if_exists="replace",
                        index=False)
#%% -------------------------分隔線-------------------------
from contextlib import closing
 
with closing(sqlite3.connect(demo_db)) as conn:   # 離開時自動 close()
    with conn:                                    # 離開時自動 commit()
        stock_df.to_sql("raw_prices",
                        conn,
                        if_exists="replace",
                        index=False)
#%% -------------------------分隔線-------------------------
 
 
 
#ch3
 
 
 
 
db_file = f"{db_dir}/04-stock_data.db"       
# 正式資料庫，從這章開始都用它 (db_dir 在第 2 章定義)
conn = sqlite3.connect(db_file)
conn.execute("PRAGMA foreign_keys = ON")   
# 打開外鍵檢查：SQLite 預設是關的，每條新連線都要再執行一次
cursor = conn.cursor()
# 游標：負責執行 SQL、取回結果
#%% -------------------------分隔線-------------------------
 
cursor.execute("""
    CREATE TABLE IF NOT EXISTS tickers (
        ticker      TEXT NOT NULL PRIMARY KEY,    
        name        TEXT NOT NULL,                 
        asset_type  TEXT NOT NULL                  
                    CHECK (asset_type IN ('INDEX', 'STOCK', 'ETF')),
        exchange    TEXT,                          
        currency    TEXT NOT NULL DEFAULT 'TWD'    
    )
""")
print("tickers資料表格式 建立完成")
#%% -------------------------分隔線-------------------------
 
cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_prices (
        ticker      TEXT NOT NULL,          
        trade_date  TEXT NOT NULL           
                    CHECK (date(trade_date) IS trade_date),   
        open        REAL,                   
        high        REAL,                  
        low         REAL,                   
        close       REAL NOT NULL,          
        volume      INTEGER,                
        PRIMARY KEY (ticker, trade_date),   
 
        FOREIGN KEY (ticker) REFERENCES tickers (ticker)   
            ON UPDATE CASCADE                              
            ON DELETE CASCADE                             
    ) WITHOUT ROWID
""")
conn.commit()
print("daily_prices資料表格式 建立完成")
 
print("foreign_keys 設定值：", cursor.execute("PRAGMA foreign_keys").fetchone()[0])   
# 1 = 開啟，0 = 關閉
#%% -------------------------分隔線-------------------------
 
def connect(path):
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
#%% -------------------------分隔線-------------------------
 
 
 
 
#ch4
 
 
 
 
#%% -------------------------分隔線-------------------------
 
TICKER_INFO = {   # ticker: (名稱, 類型, 交易所)
    "^TWII":   ("臺灣加權股價指數", "INDEX", "TWSE"),
    "2330.TW": ("台積電",           "STOCK", "TWSE"),
    }
 
for ticker in tickers:   # tickers 是第 1 章整理好的代號清單
    name, asset_type, exchange = TICKER_INFO[ticker]
    cursor.execute("""
        INSERT INTO tickers (ticker, name, asset_type, exchange)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (ticker) DO UPDATE SET     -- 代號已存在：不報錯，改成更新
            name       = excluded.name,
            asset_type = excluded.asset_type,
            exchange   = excluded.exchange
    """, (ticker, name, asset_type, exchange))
 
conn.commit()
print(pd.read_sql_query("SELECT * FROM tickers", conn))
#%% -------------------------分隔線-------------------------
for _, row in stock_df.iterrows():
    volume = None if pd.isna(row["Volume"]) else int(row["Volume"])
    # 成交量缺值 (NaN) → None，寫進資料庫會變成 NULL；
    # int(NaN) 會直接報錯，所以要先判斷
 
    cursor.execute("""
        INSERT INTO daily_prices
            (ticker, trade_date, open, high, low, close, volume)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (ticker, trade_date) DO UPDATE SET   -- 若 (ticker, trade_date) 已存在：
            open      = excluded.open,                   -- 不報錯，改成用新值覆蓋舊值
            high      = excluded.high,
            low       = excluded.low,
            close     = excluded.close,
            volume    = excluded.volume
    """, (
        row["Ticker"],
        row["Date"],
        float(row["Open"]),
        float(row["High"]),
        float(row["Low"]),
        float(row["Close"]),
        volume,
    ))
 
conn.commit()   
# 一定要 commit，變更才會真正寫進 .db 檔案
 
print("寫入完成")
#%% -------------------------分隔線-------------------------
 
pd.read_sql_query("""
    SELECT ticker, COUNT(*) AS total_rows
    FROM daily_prices
    GROUP BY ticker
""", conn)
#%% -------------------------分隔線-------------------------
# 測試 1：寫入「主檔沒有的代號」→ 外鍵擋下
try:
    cursor.execute("INSERT INTO daily_prices (ticker, trade_date, close) VALUES ('9999.TW', '2025-01-02', 100)")
except sqlite3.IntegrityError as e:
    print("✅ 外鍵擋下：", e)
 
# 測試 2：日期格式錯誤 → CHECK 擋下
try:
    cursor.execute("INSERT INTO daily_prices (ticker, trade_date, close) VALUES ('2330.TW', '2026/01/03', 100)")
except sqlite3.IntegrityError as e:
    print("✅ 日期格式擋下：", e)
 
# 測試 3：把「既有的價格」改成主檔沒有的代號 → 外鍵一樣擋下 (修改也會檢查)
try:
    cursor.execute("""
        UPDATE daily_prices SET ticker = '9999.TW'
        WHERE ticker = '2330.TW'
          AND trade_date = (SELECT MIN(trade_date) FROM daily_prices WHERE ticker = '2330.TW')
    """)
except sqlite3.IntegrityError as e:
    print("✅ 修改代號也被外鍵擋下：", e)

conn.rollback()
 
# 這三句都失敗了，沒有任何東西被寫入；
# rollback 只是把交易收乾淨
#%% -------------------------分隔線-------------------------
 
 
 
 
 
#ch5
 
 
 
 
#%% -------------------------分隔線-------------------------
cursor.execute(
    "SELECT trade_date, open FROM daily_prices " \
    "WHERE ticker = '2330.TW' " \
    "ORDER BY trade_date DESC " \
    "LIMIT 8")
cursor.fetchall()
#cursor.fetchall()[0]   # 取第 1 筆 (Python 索引從 0 開始)
#cursor.fetchall()[1:4]   # 取第 2 到4  筆 
# "查詢資料" \、寫成一直行、抑或是三個引號 都能成功讀取 p.s 對齊為了好看
# fetchall() 取回全部；
# fetchone() 只取一筆
#%% -------------------------分隔線-------------------------

#cursor.execute(...) 搭配 .fetchall()回傳型態是Python 原生的 List
#裡面包著 Tuple（元組），每一列是一個 Tuple，Tuple 裡面是每個欄位的值。
#pd.read_sql_query(...)回傳型態是Pandas DataFrame表格

#%% -------------------------分隔線-------------------------
print(pd.read_sql_query("""
    SELECT*FROM daily_prices     -- * 代表所有欄位
    WHERE ticker = ?             -- 只看其中一檔
    ORDER BY trade_date DESC     -- 依日期「由新到舊」(DESC)；由舊到新是 ASC
    LIMIT 10                     -- 只取前 10 筆
""",conn,params=("2330.TW",)))
#如果沒有想強迫1-10,只需照上述print就行。
#%% -------------------------分隔線-------------------------

#查看最新 5 筆
df1 = pd.read_sql_query("""
    SELECT * FROM daily_prices   -- * 代表所有欄位
    WHERE ticker = ?             -- 只看其中一檔
    ORDER BY trade_date DESC     -- 依日期「由新到舊」(DESC)；由舊到新是 ASC
    LIMIT 10                     -- 只取前 10 筆
""",conn,params=("2330.TW",))
#在CH3已經設定conn = sqlite3.connect(db_file) 連線至資料庫
# 想看台指，改成 "^TWII" 就好
df1.index = range(1, len(df1) + 1)
# 調整索引為 1 到 10 ，不調整會變成 0 到 9
print("台積電最新 10 筆：", "\n")
print(df1)

"""
conn 是提供給 Pandas 存取資料庫的連線通道；
params 則是使用參數化查詢，將 '2330.TW' 安全地填入 SQL 裡的問號 ? 佔位符。
後面加上逗號，是為了讓 Python 正確將其辨識為長度為 1 的Tuple傳入。
"""
#%% -------------------------分隔線-------------------------
cursor.execute("SELECT * FROM daily_prices WHERE ticker = ? ORDER BY trade_date DESC LIMIT 10 ", ("2330.TW",))
cursor.fetchall()   
"""
註一:上述cursor.execute也是一種寫法，使用參數化查詢，
    將 '2330.TW' 安全地填入 SQL 裡的問號 ? 佔位符。
    不需要像pd.read_sql_query()一樣傳入 conn，因為 cursor 已經綁定了連線。
    但欄位名需另外查 cursor.description 
註二:不需要params=()，因為預設 cursor.execute(sql, parameters=())
    ("2330.TW",)已經默認成參數
註三:也不用conn 因為在第三章已經cursor = conn.cursor()已經連線至資料表
註四:pd.read_sql_query(sql, conn, params=("2330.TW",))此為固定寫法
    sql, conn, params要依照此順序傳入，否則會報錯
"""

#%% -------------------------分隔線-------------------------
#用 WHERE 篩選
df2 = pd.read_sql_query("""
    SELECT trade_date, close, volume   -- 只挑需要的 3 個欄位
    FROM daily_prices
    WHERE ticker = ? 
    AND close > ?     -- 兩個條件都要成立 AND一定要在WHERE後面
    ORDER BY close DESC
    LIMIT 5
    
""", conn, params=("2330.TW", 1000))  
df2.index = range(1, len(df2) + 1) 
print("台積電收盤價大於 1000 的前 5 筆：","\n")
print(df2)
# ? 對應的值：代號、門檻 1000，可以自己改改看
#%% -------------------------分隔線-------------------------
#統計函數 + 分組
df3 = pd.read_sql_query("""
    SELECT ticker,
        COUNT(*)             AS total_rows,    -- 總筆數
        ROUND(AVG(close), 2) AS avg_close,     -- 收盤價平均
        MAX(high)            AS highest,       -- 最高價的最大值
        MIN(low)             AS lowest,        -- 最低價的最小值
        SUM(volume)          AS total_volume   -- 成交量總和
    FROM daily_prices
    GROUP BY ticker                            -- 依代號分組：兩檔各算一列
""", conn)
#COUNT / AVG / MAX / MIN / SUM 叫做「聚合函數」： 把很多列彙總成一個數字。
#COUNT(*)：算「所有列數」（包含 NULL）, COUNT(column)：只算有值得筆數
#ROUND()是SQL內建的數值四捨五入函數
#ROUND(AVG(close), 2)中的2表示將收盤價平均值四捨五入到小數點後兩位。
df3.index = range(1, len(df3) + 1)
print("各檔統計：","\n")
print(df3)
#%% -------------------------分隔線-------------------------
#日期範圍 BETWEEN
df4 = pd.read_sql_query("""
    SELECT trade_date, open, close,
    ROUND(close - open, 2) AS price_change   -- 在 SQL 裡直接做運算
    FROM daily_prices
    WHERE ticker = ? AND trade_date BETWEEN ? AND ?     -- 含頭含尾
    ORDER BY trade_date 
""", conn, params=("2330.TW", "2025-06-01", "2025-06-30"))
df4.index = range(1, len(df4) + 1)
print("台積電 2025 年 6 月的每日漲跌：","\n")
print(df4)
#%% -------------------------分隔線-------------------------
#分組統計每月平均收盤價
df5 = pd.read_sql_query("""
    SELECT
        strftime('%Y-%m', trade_date) AS year_month,    -- 把 2025-06-12 裁成 2025-06
        COUNT(*)                      AS trading_days,  -- 該月交易日數
        ROUND(AVG(close), 2)          AS avg_close,
        MAX(close)                    AS max_close,
        MIN(close)                    AS min_close
    FROM daily_prices
    WHERE ticker = ?
    GROUP BY year_month   -- 同月份的列歸成一組，再各自統計
    ORDER BY year_month
""", conn, params=("^TWII",))
df5.index = range(1, len(df5) + 1)
print("加權指數每月統計：", "\n")
print(df5)
"""
strftime 的意思是 string format time，用 %Y、%m 這類代碼，把日期按指定格式輸出成文字。除了改顯示格式，也可以只取出年、月或星期幾
只按年份分組（年線）	     strftime('%Y', trade_date)	'2025'
只按月份統計（看季節性）	  strftime('%m', trade_date)	'06'
年月（本題寫法）	         strftime('%Y-%m', trade_date)	'2025-06'
換成斜線顯示	            strftime('%Y/%m', trade_date)	'2025/06'

"""
#%% -------------------------分隔線-------------------------
#JOIN 把兩張表接起來
df6 = pd.read_sql_query("""
    SELECT t.ticker, t.name, p.trade_date, p.close
    FROM daily_prices AS p                                            -- AS p：幫表取短名字，後面比較好寫
    JOIN tickers      AS t ON t.ticker = p.ticker                     -- 依 ticker 把兩張表接起來
    WHERE p.trade_date = (SELECT MAX(trade_date) FROM daily_prices)   -- MAX(trade_date)：找出最新的一天
    ORDER BY t.ticker
    limit 2
""", conn)

df6.index = range(1, len(df6) + 1)
print("附有中文名稱的價格：", "\n")
print(df6)

"""
如果不用 JOIN,我們就必須在 daily_prices 價格表裡面，每天、每一筆都重複寫入「台積電」這三個字。
例如以下表格:
ticker	 name	trade_date	close
2330.TW	 台積電	 2025-06-12	 1000
2330.TW	 台積電	 2025-06-13	 1010
2330.TW	 台積電	 2025-06-14	 1020
...
幾千筆資料就會重複存幾千次中文字，不僅非常浪費硬碟空間，
而且未來萬一公司改名，就要去修改幾千筆資料，容易改漏改錯。
"""

"""
將標的基本資料抽離成母表 tickers,價格表只留 ticker 代號做外鍵連結。
當報表需要中文名稱時，「在查詢當下才用 JOIN 依據 ticker 動態接起來」，
既省空間又能保證資料一致性。
"""

#%% -------------------------分隔線-------------------------
#把常用的 JOIN 存成檢視表 (View)
cursor.execute("""
    CREATE VIEW IF NOT EXISTS v_prices AS
    SELECT p.ticker, t.name, p.trade_date, p.open, p.high, p.low, p.close, p.volume
    FROM daily_prices AS p
    JOIN tickers      AS t ON t.ticker = p.ticker
""")
conn.commit()
#%% -------------------------分隔線-------------------------
 
# 之後想查「附有中文名稱的價格」，
# 直接查 v_prices 就好，不用再寫 JOIN

df7 = pd.read_sql_query("""
    SELECT * FROM v_prices
    WHERE ticker = ?
    ORDER BY trade_date DESC
    LIMIT 3
""", conn, params=("^TWII",))
df7.index = range(1, len(df7) + 1)
print("v_prices 檢視表的最新 3 筆：", "\n")
print(df7)

#5.6 中join建立查詢後便不復存在，是「用完就丟」，5.7則是「幫它取個名字存起來」


#%% -------------------------分隔線-------------------------
#兩檔並排比較
#CASE WHEN ticker = 'A' THEN close END 的意思是： 「是 A 這檔才取收盤價，不是就給 NULL」
df8 = pd.read_sql_query("""
    SELECT trade_date,

    MAX(CASE WHEN ticker = '^TWII' THEN close END) AS twii_close,   
    MAX(CASE WHEN ticker = '2330.TW' THEN close END) AS tsmc_close 

    FROM daily_prices
    GROUP BY trade_date   -- 同一天的兩列歸成一組
    ORDER BY trade_date DESC
    LIMIT 5
""", conn)
df8.index = range(1, len(df8) + 1)
print("兩檔並排比較：", "\n")
print(df8)
#%% -------------------------分隔線-------------------------

# 【步驟 1】原始資料 daily_prices（長表：每檔每天一列，同一天有 2 列）
#   trade_date   ticker    close
#   2025-12-31   ^TWII     28963.60
#   2025-12-31   2330.TW    1536.33
#   2025-12-30   ^TWII     28707.13
#   2025-12-30   2330.TW    1506.59
#   ...（同理其餘日期，每天都是 2 列）

# 【步驟 2】CASE WHEN 分流：不是這檔就給 NULL（此時還是 2 列）
#   trade_date   twii_close   tsmc_close
#   2025-12-31   28963.60     NULL
#   2025-12-31   NULL         1536.33
#   2025-12-30   28707.13     NULL
#   2025-12-30   NULL         1506.59

# 【步驟 3】GROUP BY trade_date：同一天的 2 列疊成 1 組
#   以 2025-12-31 這組為例，每個欄位手上有 2 個值：
#     twii_close 欄 → [28963.60, NULL]
#     tsmc_close 欄 → [NULL, 1536.33]

# 【步驟 4】MAX() 先跳過 NULL，再挑最大值
#   每欄只剩 1 個真值，所以挑出來的就是那個真值：
#     MAX(28963.60, NULL) → 28963.60
#     MAX(NULL, 1536.33)  → 1536.33
#   (這裡 MAX 不是在比大小，只是借它「忽略 NULL」；換成 MIN / SUM 結果一樣)

# 【步驟 5】ORDER BY trade_date DESC + LIMIT 5：由新到舊，取前 5 列
#   trade_date   twii_close   tsmc_close
#   2025-12-31   28963.60     1536.33
#   2025-12-30   28707.13     1506.59
#   2025-12-29   28810.89     1516.50
#   2025-12-26   28556.02     1496.68
#   2025-12-24   28371.98     1481.81

#【為什麼這樣做】
#   長表要上下對照兩檔很不方便；變成寬表後，
#   同一天的加權指數與台積電收盤價並排，一眼就能比較。
#%% -------------------------分隔線-------------------------
 
 
 
#ch6
 
 
 
#%% -------------------------分隔線-------------------------
# EX：把主檔裡的代號 2330.TW 改成 TSMC
cursor.execute("UPDATE tickers SET ticker = ? WHERE ticker = ?",("TSMC", "2330.TW") )
print(f"主檔更新了 {cursor.rowcount} 筆")   # rowcount：這個指令影響了幾筆
 
# 我們只改了主檔，
# 但外鍵的 ON UPDATE CASCADE 已經自動把價格表裡的代號也一起改了
cursor.execute("SELECT COUNT(*) FROM daily_prices WHERE ticker = ?", ("TSMC",))
print("價格表裡代號變成 TSMC 的有", cursor.fetchone()[0], "筆")

#fetchone() 會抓回第一列資料，格式為元組 (Tuple)，例如 (2460,)
# 後方加上 [0] 是為了取出元組內「第 0 個位置（即第 1 個欄位）」的純整數 2460
# 若不加 [0]，變數 n 會維持元組型態
# 若資料不是 tuple，例如：("2025-06-12",)，則會報錯，因為元組才有索引位置。

#%% -------------------------分隔線-------------------------
 
# 示範完畢，改回來
cursor.execute(
    "UPDATE tickers SET ticker = ? WHERE ticker = ?",
    ("2330.TW", "TSMC"),
    )
conn.commit()
 
#%% -------------------------分隔線-------------------------
# 準備刪除這個日期「之前」的資料 (兩檔都會被刪)
cutoff = "2025-02-01"   

#刪除資料前，先用 SELECT COUNT(*) 確認會刪掉幾筆
cursor.execute("SELECT COUNT(*) FROM daily_prices WHERE trade_date < ?", (cutoff,))
n = cursor.fetchone()[0]
print(f"準備刪除 {n} 筆")
 
if n > 0:
    cursor.execute("DELETE FROM daily_prices WHERE trade_date < ?", (cutoff,))
    print(f"實際刪除 {cursor.rowcount} 筆")
conn.commit()

#%% -------------------------分隔線-------------------------
#外鍵 ON DELETE CASCADE 的效果： 刪掉主檔的某個代號，它的價格也會一起刪掉。 
#下面用一檔「臨時代號」示範，不會動到正式資料
 
# 先建一檔臨時代號，並替它寫一筆價格
cursor.execute("INSERT INTO tickers (ticker, name, asset_type) VALUES ('TEST.TW', '測試用', 'STOCK')")
cursor.execute("INSERT INTO daily_prices (ticker, trade_date, close) VALUES ('TEST.TW', '2025-01-02', 100)")
 
cursor.execute("SELECT COUNT(*) FROM daily_prices WHERE ticker = 'TEST.TW'")
print("刪除主檔之前，TEST.TW 的價格筆數：", cursor.fetchone()[0])
 
cursor.execute("DELETE FROM tickers WHERE ticker = 'TEST.TW'")
# 只刪主檔那一列 (記得寫 WHERE，不然會整張表都刪掉)

 
cursor.execute("SELECT COUNT(*) FROM daily_prices WHERE ticker = 'TEST.TW'")
print("刪除主檔之後，TEST.TW 的價格筆數：", cursor.fetchone()[0])   
# 被 ON DELETE CASCADE 連動刪除，變成 0
conn.commit()
#%% -------------------------分隔線-------------------------
 
 
 
#ch7 本章目標： 了解索引是什麼、什麼時候需要， 並親眼確認資料庫有用到它.
 
 
 
#%% -------------------------分隔線-------------------------
cursor.execute("""
    CREATE INDEX IF NOT EXISTS idx_prices_date   
    ON daily_prices (trade_date)                 
""")
conn.commit()
print("索引建立完成")
#%% -------------------------分隔線-------------------------
 
def show_plan(sql):
    # 印出 SQLite 打算怎麼執行這句查詢
    plan = cursor.execute("EXPLAIN QUERY PLAN " + sql).fetchall()
    print(plan[0][3])
#fetchall()ch5有提到，會把所有結果抓回來，放在一個 list 裡面。每一列是 tuple，tuple 裡面有 4 個欄位：
# 0 號位置：id（這個步驟的編號）,1 號位置：parent（它是哪個步驟的子步驟）
# 2 號位置：notused（未使用的內部代號）,3 號位置：detail（執行細節的文字說明）
#%% -------------------------分隔線-------------------------
 
# (1) 只用日期查：主鍵幫不上忙，改用我們建的索引
show_plan("SELECT * FROM daily_prices WHERE trade_date = '2025-06-12'")
# 應該會看到 SEARCH ... USING INDEX idx_prices_date
 
# (2) 同一句，但在欄位前面加一個 + (一元加號)：
# 不改變比對結果，卻讓 SQLite 不能用索引，等於示範「沒有索引」的樣子
show_plan("SELECT * FROM daily_prices WHERE +trade_date = '2025-06-12'")
# 應該會看到 SCAN daily_prices (逐列掃描)
 
# (3) 先指定代號再給日期範圍：直接用主鍵 (ticker, trade_date)
show_plan("""SELECT * FROM daily_prices
             WHERE ticker = '2330.TW' AND trade_date BETWEEN '2025-06-01' AND '2025-06-30'""")
# 應該會看到 SEARCH ... USING PRIMARY KEY 此條件下，主鍵就能幫忙了
 
#看到 SEARCH ... USING INDEX idx_prices_date 就代表有用到索引。
#看到 SCAN daily_prices 就是逐列掃描 (沒有索引可用)。
 
#%% -------------------------分隔線-------------------------
 
 
 
#ch8 模擬「隔天重新打開 Python，只想知道這個資料庫裡到底有什麼」。 這章只讀不寫.
 
 
#%% -------------------------分隔線-------------------------
 
#8.1 關閉原本的連線，重新開啟 (唯讀)
"""
第 8 章開頭，把第 3 章的 sqlite3 連線 commit 並關閉，再用 SQLAlchemy 以唯讀模式重新連線，
確保接下來只做檢視、不會改動資料。連線前先檢查檔案存在，避免 SQLite 自動建出空資料庫。
最後建立 inspect 檢查器，用來查詢資料庫的結構資訊。
"""
conn.commit()   # 確保前面的變更都已寫入檔案
conn.close()    # 關閉第 3 章建立的 sqlite3 連線，之後不再使用它
#%% -------------------------分隔線-------------------------
 

from sqlalchemy import create_engine, inspect, text
#sqlalchemy 是 Python 程式語言中的開源 SQL 工具包與物件關聯對映（ORM, Object-Relational Mapper） 框架。
#它讓開發者可以直接用 Python 程式碼和類別來操作資料庫，而不需要手動撰寫大量的 SQL 語句。
if not os.path.exists(db_file):
    # 檢查檔案存在嗎，檔案不存在時，connect() 會偷偷建立一個空資料庫；先檢查，避免誤建
    raise FileNotFoundError(f"找不到 {db_file}，請先執行前面的章節")

# mode=ro：唯讀開啟 (read-only)。就算不小心下了 CREATE / INSERT 也會被擋下
engine = create_engine(f"sqlite:///file:{db_file}?mode=ro&uri=true")
#不能有間隔 不然會抓不到表 ， ? 單純間隔而已
#告訴 Python「資料庫檔案在哪裡、要用什麼規則連線」,只能開門看、不能把東西搬進去改
 
insp = inspect(engine)   # 建立「檢查器」
#向資料庫查詢它的結構資訊 (資料表、欄位、主鍵、外鍵、索引)，整理成 Python 看得懂的清單

#text(...) 是 SQLAlchemy 裡面的專用函數，它的功用是：「把普通的 Python 字串，正式包裝成 SQLAlchemy 認得的『純 SQL 指令物件』
 #%% -------------------------分隔線-------------------------

#8.2 資料庫總覽：幾張表、各幾筆

"""
8.2 先用檢查器列出所有資料表與檢視表，再用迴圈逐表盤點：筆數用 COUNT(*) 計算，因為 inspect 只提供結構、不提供資料量；
主鍵、外鍵、索引、欄位數則用檢查器查詢。每張表的結果整理成字典加進 list，最後轉成 DataFrame 輸出成總覽表。
"""


table_names = insp.get_table_names()
view_names = insp.get_view_names()
print(f"資料庫：{db_file}")
print(f"資料表共 {len(table_names)} 張：{table_names}")
print(f"檢視表共 {len(view_names)} 個：{view_names} (檢視表只存查詢語句，不存資料)")

rows = []
# 暫存每張資料表稽核結果的容器清單。我們在迴圈中逐一盤點每張表並透過 .append() 將規格字典加入清單，
# 最後交由 pd.DataFrame(rows) 組裝成資料庫全景總覽儀表板。 

# 安全開啟資料庫連線 (使用 with 語法，中間程式報錯，區塊結束也一定會自動斷線)
with engine.connect() as c:
    for t in table_names:  # 跑迴圈逐一盤點每一張資料表
        # 1. 執行 SQL COUNT(*) 計算該表的資料總筆數
        # 2. text() 讓 SQLAlchemy 認得這是 SQL 語句
        # 3. scalar() 直接取出數值
        n = c.execute(text(f'SELECT COUNT(*) FROM "{t}"')).scalar()
        #   ^ 叫這條連線 c 幫忙執行這句 SQL
        # 2. 透過檢查器 (insp) 抓出該表的主鍵欄位清單 (如: ['ticker', 'trade_date'])
        pk = insp.get_pk_constraint(t)["constrained_columns"]

        """Primary Key 的英文縮寫,用 pk 來暫存這張表的主鍵欄位清單
        constrained_columns 是 get_pk_constraint() 回傳組成主鍵的欄位，其值為主鍵欄位名稱清單。"""

        # 3. 將該表的所有關鍵規格打包成字典，加入清單
        rows.append({                                     #寫入rows
            "資料表": t,"筆數": n,
            "欄位數": len(insp.get_columns(t)),            # 計算有幾個直欄
            "主鍵欄位": ", ".join(pk),                     # 將主鍵串成易讀字串 ['ticker', 'trade_date']--> ticker, trade_date
            "複合主鍵": "是" if len(pk) > 1 else "否",      # 主鍵超過 1 個欄位就是複合主鍵
            "外鍵數": len(insp.get_foreign_keys(t)),       # 設定了幾個外鍵約束
            "自訂索引數": len(insp.get_indexes(t))         # 額外建立了幾個查詢索引
        })
 
# 將整理好的清單轉為 Pandas DataFrame，漂亮輸出資料庫全景總覽表
print(pd.DataFrame(rows))
#%% -------------------------分隔線-------------------------
"""
8.3 用 get_columns 取得每個欄位的規格，轉成 DataFrame 後挑出五個重點：欄位名稱、型態、是否允許空值、預設值、以及是否為主鍵。
其中 primary_key 欄位的數字代表它在主鍵中的順序，daily_prices 的 ticker 是 1、trade_date 是 2，可以看出這是複合主鍵。
"""
#8.3每張資料表的欄位結構
for t in table_names:
    print(f"【{t}】欄位結構")
    # 1. 叫檢查器 (insp) 抓出資料表 t 的所有欄位規格，轉成 DataFrame 表格
    cols = pd.DataFrame(insp.get_columns(t))

    # 2. 把「沒有預設值」的格子，補上一個 - 方便閱讀。
    cols["default"] = cols["default"].fillna("-")   

    # 3. 挑選重點規格欄位並轉為文字印出：
    #name: 欄位名稱 (如 close, volume)
    #type: 資料型態 (如 REAL 小數, INTEGER 整數)
    #nullable: 是否能為空值 (True 能為空 / False 不能為空)
    #default: 預設值 (沒給值時會自動帶入的內容)
    #primary_key: 0 = 不是主鍵；1、2... = 是主鍵，數字代表它在主鍵中的順序
    #複合主鍵：ticker 是 1、trade_date 是 2

    print(cols[["name", "type", "nullable", "default", "primary_key"]].astype(str))
    #是兩層括號的原因： 外層是「取欄位」的語法，內層是「你要的欄位清單」。只取一欄時才可以只用一層。
    #astype(str) 是把所有欄位都轉成文字，astype 的意思是 as type ＝ 轉成某種型態，str 就是字串

#%% -------------------------分隔線-------------------------
"""
8.4 逐表檢查主鍵與外鍵。主鍵用 get_pk_constraint，欄位超過一個就是複合主鍵。
外鍵原本用 SQLAlchemy 的 get_foreign_keys，但它是解析建表文字取得選項，遇到建表語法中的中文註解會讀不到 CASCADE 規則，
所以改用 SQLite 原生的 PRAGMA foreign_key_list，直接讀取內部紀錄，結果比較可靠
"""
#8.4 有使用複合主鍵、外鍵嗎？
for t in table_names:
    pk = insp.get_pk_constraint(t)["constrained_columns"]
    print(f"【{t}】")
    print(f"主鍵：{pk} → {'複合主鍵 (多個欄位組合)' if len(pk) > 1 else '單一欄位主鍵'}")

    fks = insp.get_foreign_keys(t)
    if not fks:
        print("  外鍵：無")
    #referred_table	= 指向哪張表:tickers
    #referred_columns = 指向那張表的哪個欄位:['ticker']
    #options = 連動規則	: ON UPDATE / ON DELETE CASCADE
    for fk in fks:
            print(f"外鍵：{fk['constrained_columns']} → "
                  f"{fk['referred_table']}.{fk['referred_columns']}，選項 {fk['options']}")
#%% -------------------------分隔線-------------------------

# 8.4 改版
for t in table_names:
    
    pk = insp.get_pk_constraint(t)["constrained_columns"]
    print(f"【{t}】")
    # 1. 透過檢查器抓出該表的主鍵欄位清單 (如: ['ticker', 'trade_date'])
    # 主鍵欄位超過 1 個即為複合主鍵，否則為單一主鍵
    print(f"  主鍵：{pk} → {'複合主鍵 (多個欄位組合)' if len(pk) > 1 else '單一欄位主鍵'}")

    # 2. 查詢外鍵：改用 SQLite 原生指令 PRAGMA foreign_key_list 來讀取
    #    原因：SQLAlchemy 的 fk['options'] 會去解析當初建表的文字；
    #    若建表語法帶有 '--' 中文註解，容易干擾解析導致 options 變成空字典 {}
    with engine.connect() as c:
        fk_rows = c.execute(text(f'PRAGMA foreign_key_list("{t}")')).fetchall()

    # SQLite 底層回傳的元組欄位規格固定為：
    # r[0]=id(外鍵編號), r[1]=seq(欄位序號), r[2]=table(母表), r[3]=from(子表欄位), 
    # r[4]=to(母表欄位), r[5]=on_update(更新規則), r[6]=on_delete(刪除規則), r[7]=match(比對模式)
    if not fk_rows:
        print("  外鍵：無")
    for r in fk_rows:
        options = {"onupdate": r[5], "ondelete": r[6]}
        print(f"  外鍵：['{r[3]}'] → {r[2]}.['{r[4]}']，選項 {options}")

#%% -------------------------分隔線-------------------------

#8.5 每張資料表的前幾筆範例資料
for t in table_names:
    print(f"【{t}】前 5 筆")
    print(pd.read_sql_query(f'SELECT * FROM "{t}" LIMIT 5', engine))
#%% -------------------------分隔線-------------------------

#8.6 索引與建表語法的定義
for t in table_names:
    idxs = insp.get_indexes(t)
    print(f"【{t}】", "沒有自訂索引" if not idxs else " ")

    for i in idxs:
        print(f"  - {i['name']}，欄位 {i['column_names']}，unique={bool(i['unique'])}")
        #如果是 unique=True：資料有唯一性要求，資料庫會強制規定「整張表同一個日期只能出現一次」在此不合理。
        #bool() 就是把 0 / 1 轉成 True / False 再印出來
#%% -------------------------分隔線-------------------------
#每個 SQLite 資料庫裡都有一張內建的隱藏表叫 sqlite_master 
#記錄資料庫裡的 type, name, tbl_name, sql
#用sqlite_master，看資料庫裡所有物件及它們當初的建立語法
#某張表的主鍵用了 AUTOINCREMENT（自動遞增編號）時，SQLite 會自動多建一張叫 sqlite_sequence 的TABLE，用來記錄「每張表編號用到第幾號了」。
#AUTOINCREMENT 是 ”實數“ 主鍵的自動遞增流水號功能。它會確保每筆新增的資料自動取得唯一的連續編號，而且即便舊資料被刪除，用過的號碼也絕不重複回收利用。
objs = pd.read_sql_query(text("""
    SELECT type, name, tbl_name, sql   -- 物件類型、名稱、所屬資料表、建立語法
    FROM sqlite_master
    WHERE name 
    NOT LIKE 'sqlite!_sequence' 
    ESCAPE '!'
    
    -- LIKE 比對時，底線 _ 是萬用字元，代表「任意一個字」，不是真的底線。
    -- 所以 sqlite_sequence 這樣寫,_ 可能被當成「任意字元」，比對到不該比的東西。
    -- 用 ESCAPE '!' 宣告「驚嘆號是跳脫符號」。
    -- 在底線前面加 !，寫成 !_ ,意思是「這個底線是真的底線，不是萬用字元」。
       
    ORDER BY type DESC, name    -- 先依種類倒序排 ex : view、table、index,同種類再依名稱排
"""), engine)
#從 objs 只挑三欄印出來，不印太長的 sql
df0 = objs[["type", "name", "tbl_name"]]
df0.index = range(1, len(df0) + 1)
print(df0)
 
for _, r in objs.iterrows():
    if pd.notna(r["sql"]):   

        """
        iterrows() 逐列走訪查詢結果，每一圈會同時回傳列編號與該列內容。
        在此只需要內容，所以編號用 _ 會在接收後自動忽略,r 就代表目前這一列，再用欄位名稱取出 type、name 和 sql。
        notna = not NA,思是「不是空值」。有內容回傳 True,空的回傳 False。用來避免印出一堆沒用的 None。
        """
        print(f"-- {r['type']}:{r['name']}")
        # 把當初建表、建 View 或建索引時寫的整段原始 SQL 字串，包含所有的換行與 -- 中文註解全部印出來
        print(r["sql"], "\n")
        """
        
    註：講義上有寫 # “sqlite_autoindex_tickers_1 是自動產生的，沒有建立語法 (sql 為空)”
   【sqlite_autoindex_tickers_1】(主鍵自動索引)
   - 類型:index (索引)
   - 何時產生：表有 PRIMARY KEY 或 UNIQUE 約束時,SQLite 自動建立
     (tickers 的 ticker TEXT PRIMARY KEY 就是這個原因)
   - 用途：保證 ticker 不重複，並加速依 ticker 查詢
   - 主鍵重複的話，SQLite 會直接拒絕那筆寫入，並丟出 IntegrityError，資料庫裡原本的資料完全不會被動到。
   - 名稱結構:sqlite_autoindex_<表名>_<第幾個>
   - sql 欄位：空值 (NULL)，因為不是用 CREATE INDEX 建立的，沒有語法可記錄

        """
#%% -------------------------分隔線-------------------------
 
#8.7 確認：這章沒有建立任何新資料表
with engine.connect() as c:
#用 try...except 把這個預料之中的錯誤接住，讓程式不要死掉，並把錯誤訊息印出來
    try:
        c.execute(text("CREATE TABLE ro_test (x INTEGER)"))   # 建一張新表，唯讀模式應該擋下
        #CREATE TABLE 表名 (欄位名 型態)
# text() 讓 SQLAlchemy 認得這是 SQL 語句
# x：欄位的名稱,INTEGER：資料型態（整數）只是為了示範簡短設計
# SQL規定新建表格裡面至少要包含「一個欄位名稱」與「它的型態」
    except Exception as e:
    #Exception:抓所有一般錯誤
        print("✅ 唯讀模式擋下了建表：" , str(e.orig))
#e.orig 代表撥開外層包裝、直接抓取 SQLite 底層原生的錯誤訊息（attempt to write a readonly database）
# str(...) 則是將該錯誤轉為純文字，在此為防呆，因為前面是逗號，若是＋則必須用str(),反之
print("資料表仍然是：", inspect(engine).get_table_names())   # 仍然只有原本那幾張
engine.dispose()                                             # 用完釋放
#收尾

# 第 8 章開頭已經 commit 並關閉 sqlite3 連線，
# engine 也已釋放，這裡不需要再處理
print("完成！資料庫檔案在：", db_file)

print("實際讀取的檔案：", os.path.abspath(db_file))