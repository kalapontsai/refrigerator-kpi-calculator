---
name: compressor_kpi_calculate
description: 冰箱壓縮機製冷性能計算規範。定義 8 個溫度點的統計規則、製冷 KPI (SH_evap/SC/TD_evap) 計算公式、判定區間、報告 4 大項結構。從 GX20 匯出的測試 CSV 自動產生 8 點統計 + KPI 摘要 + NLM 諮詢整合報告。
---

# compressor_kpi_calculate (冰箱製冷性能計算規範)

> **本 Skill 是「冰箱製冷性能計算」的唯一規範來源。**
> 所有測試紀錄處理、報告產製,皆依本規範進行。
> 若使用者未要求與其他機型比較,不主動進行比對,只做單一機種數據分析。

---

## 0. 規範定位

| 項目 | 規範內容 |
|------|---------|
| **目的** | 統一家用冰箱製冷性能報告的計算方式與呈現格式 |
| **適用範圍** | 所有家用冰箱的製冷性能測試 (無論開發/試作/量產階段) |
| **輸入** | GX20 匯出的測試 CSV (含 8 個溫度點 + 電壓/電流/功率) |
| **輸出** | Markdown / HTML 報告 (4 大項) |
| **權威優先序** | 本規範 > NotebookLM 即時諮詢 > 過往報告慣例 |

---

## 1. CSV 解析規則 (Agent 如何讀取測試紀錄)

### 1.1 必填欄位 (不足即停止作業)

| # | 標準欄位名 | 物理意義 | 單位 | 別名 (常見寫法) |
|---|-----------|----------|------|----------------|
| 1 | `datetime` | 量測時間 | ISO 或 `YYYY/M/D HH:MM` | `time`, `時間`, `日期時間`, `timestamp` |
| 2 | `F` | 冷凍庫溫度 | °C | `freezer`, `freezer_temp`, `冷凍庫`, `冷凍` |
| 3 | `R` | 冷藏庫溫度 | °C | `fridge`, `fridge_temp`, `冷藏庫`, `冷藏` |
| 4 | `EV-in` | 蒸發器入口溫度 | °C | `EV_in`, `evap_in`, `蒸發入口` |
| 5 | `EV-out` | 蒸發器出口溫度 | °C | `EV_out`, `evap_out`, `蒸發出口` |
| 6 | `COND-mid` | 冷凝管中段溫度 | °C | `COND_mid`, `cond_mid`, `冷凝中段` |
| 7 | `COND-out` | 冷凝管出口溫度 | °C | `COND_out`, `cond_out`, `冷凝出口` |
| 8 | `Dis` | 壓縮機吐出管溫度 | °C | `Discharge`, `discharge`, `排氣`, `吐出` |
| 9 | `Suction` | 壓縮機吸入管溫度 | °C | `Suc`, `suction`, `吸氣`, `吸入` |
| 10 | `V` | 電壓 | V | `volt`, `voltage`, `電壓` |
| 11 | `I` | 電流 | A | `current`, `amp`, `電流` |
| 12 | `W` | 功率 | W | `power`, `watts`, `功率` |

### 1.2 選填欄位

| 標準欄位名 | 物理意義 | 單位 | 說明 |
|-----------|----------|------|------|
| `FR` | 保鮮室溫度 (微凍室) | °C | 三門/四門冰箱才有 |
| `V_box` | 蔬果箱溫度 | °C | 三門冰箱 (與電壓 V 撞名時,用值範圍區分) |

### 1.3 欄位缺失處置

**絕對必要**: 1~12 項必填欄位缺一不可。

- **若缺任一必要欄位**:
  1. **停止所有後續作業**
  2. 通知大大重新提供,告知缺漏欄位名稱
  3. 範例通知訊息:
     > 「測試 CSV 缺少必要欄位: `EV-out`、`COND-mid`、`Suction`。
     > 請檢查 GX20 匯出設定,或重新提供完整資料後通知三寶繼續。」

- **若欄位名稱是別名 (例如 `Evap_in` 而非 `EV-in`)**:
  - 自動套用別名表對應到標準欄位
  - 在報告中註記「欄位別名對應:Evap_in → EV-in」

### 1.4 編碼與格式

| 項目 | 規範 |
|------|------|
| 編碼 | `utf-8-sig` (BOM) 優先,失敗 fallback `cp950` (BIG5) |
| 日期格式 | 自動偵測 `YYYY/M/D HH:MM`、`YYYY-MM-DD HH:MM:SS` 等 |
| 採樣頻率 | **不限** (1 min/筆 為常見,亦有 12s/筆) |
| 去重 | 依 `datetime` 排序去重 |
| 缺值 | 線性內插補值 (前後各 1 點平均) |

### 1.5 CSV 範例 (標準格式)

```csv
datetime,F,R,EV-in,EV-out,COND-mid,COND-out,Dis,Suction,V,I,W
2026/7/6 08:57,-21.6,4.2,-17.6,-16.9,30.7,29.6,33.2,31.2,110.04,0,0.6
2026/7/6 08:58,-21.5,4.2,-17.4,-16.8,30.8,29.7,33.0,31.4,110.04,0,0.6
```

---

## 2. 8 個溫度點統計規則

### 2.1 取值範圍

**必要條件 (同時滿足)**:

| # | 條件 | 說明 |
|---|------|------|
| 1 | **不含除霜段** | 排除所有除霜段 (偵測方式見 §2.2) |
| 2 | **至少 3 個穩定循環段** | 連續 ON/OFF cycle,週期長度變化 ≤ 20% |
| 3 | **每段取末 10 分鐘** | ON 段末 10 分鐘的平均 (末段穩態信號,見 §2.3) |

### 2.2 除霜段偵測 (三條件 AND)

```
① 連續 OFF (W < threshold_on) ≥ off_minutes 分鐘
② 之後 W ≥ heater_w 連續 ≥ heater_min_minutes 分鐘 (加熱器啟動)
③ 冷凍庫溫度連續上升 ≥ freezer_rise_c°C
```

預設參數:
- `threshold_on = 5.0` W (壓縮機 ON 門檻)
- `heater_w = 150.0` W (加熱器功率門檻)
- `off_minutes = 60` minutes
- `heater_min_minutes = 1` minutes
- `freezer_rise_c = 5.0` °C

### 2.3 取樣規則:「ON 段末 10 分鐘」硬規則

> **2026-07-04 大大定案** — 任何製冷 KPI 計算,皆以下規則取樣。

| 規則 | 說明 |
|------|------|
| **取樣區間** | 每個壓縮機 ON 段的**最後 10 分鐘** (例如 12s/筆 → 末 50 點;1 min/筆 → 末 10 點) |
| **物理解釋** | ON 段末段蒸發器/冷凝器溫度場完全建立,SC/TD 達到平衡 |
| **頭尾段捨棄** | 第1/最後段的紀錄不完整,應排除不計 |
| **多段比較時** | 先抓「連續段」(排除環境變因),再用「末 10 分鐘」取樣 |

### 2.4 統計項目 (每個溫度點)

對每個溫度點 (F, R, EV-in, EV-out, COND-mid, COND-out, Dis, Suction),輸出:

| 統計項 | 公式 | 單位 |
|--------|------|------|
| **平均 (Mean)** | $\bar{x} = \frac{1}{n}\sum x_i$ | °C |
| **最大 (Max)** | $\max(x_i)$ | °C |
| **最小 (Min)** | $\min(x_i)$ | °C |
| **標準差 (Std)** | $\sigma = \sqrt{\frac{1}{n}\sum(x_i-\bar{x})^2}$ | °C |

樣本量: 取所有 ON 段末 10 分鐘的合併樣本 (例如 8 cycles × 10 min/cycle = 80 個樣本)。

---

## 3. 製冷 KPI 計算公式

> 三大 KPI 的計算因子重新定義如下,源自熱力學嚴格定義與 NLM 交叉驗證。

### 3.1 蒸發器過熱度 SH<sub>evap</sub>

**熱力學定義**: 蒸發器出口冷媒溫度與飽和蒸發溫度的差值。

$$\text{SH}_{evap} = T_{evap\text{-}out} - T_E \quad [K]$$

其中:
- $T_{evap\text{-}out}$ = 蒸發器出口管表實測溫度 (= `EV-out`)
- $T_E$ = 對應低壓側壓力的飽和蒸發溫度

**無壓力計時的工程近似**:

$$\text{SH}_{evap} \approx T_{evap\text{-}out} - T_{EV\text{-}in} = \text{EV-out} - \text{EV-in}$$

**近似根據**: 冷媒通過膨脹裝置後進入兩相區,在蒸發器前段至中段進行恆溫相變,其管路表面溫度基本等同於飽和溫度。

**判定區間**:

| 區間 | SH<sub>evap</sub> | 判定 | 物理解釋 |
|------|-------------------|------|---------|
| 不足 | > 3 K (尤其 > 5 K) | **過熱段過長** | 充填量不足 / 蒸發器過大,蒸發器利用率差 |
| **甜蜜點** | **1 ~ 3 K** | **OK** | 蒸發器兩相區完整,冷媒利用率最佳 |
| 過充 | < 1 K | **過充** | 液態冷媒可能被吸入壓縮機,液擊風險 |

### 3.2 冷凝器過冷度 SC

**熱力學定義**: 飽和冷凝溫度與冷凝器出口液態冷媒溫度的差值。

$$\text{SC} = T_C - T_{cond\text{-}out} \quad [K]$$

其中:
- $T_C$ = 對應冷凝壓力的飽和冷凝溫度
- $T_{cond\text{-}out}$ = 冷凝器出口端 (乾燥器或毛細管前) 實測之液體冷媒管表溫度 (= `COND-out`)

**無壓力錶的工程近似值**:

$$\text{SC} \approx T_{COND\text{-}mid} - T_{cond\text{-}out} = \text{COND-mid} - \text{COND-out}$$

**近似根據**: 冷凝器分為過熱、兩相、過冷三段。其中兩相冷凝段佔據管路大部分長度 (通常在總長 1/2 至 2/3 處),此處冷媒處於飽和狀態,溫度恆定。冷凝器中段探頭正好落在兩相區。

**⚠ 注意**:
- 公式**不取絕對值** — COND-mid 物理上必大於 COND-out (中段飽和溫度 > 出口過冷段溫度)
- 若實測 COND-mid < COND-out,代表高功率下兩相區被「吹」延伸到 mid 之後 (參考 §7.1),需分段分析,或者量測線異常。

**判定區間**:

| 區間 | SC | 判定 | 物理解釋 |
|------|-----|------|---------|
| 不足 | < 2 K | **過冷不足** | 冷凝器容量不足 / 充填不足,毛細管入口可能有閃發氣體 |
| **甜蜜點** | **2 ~ 3 K** | **OK** | 冷凝器過冷段充足,毛細管入口穩定,COP 達標 |
| 過充 | > 3 K (尤其 > 5 K) | **過冷過量** | 充填過多 / 冷凝器偏小,液態冷媒積存 |

> **甜蜜點修正**: NLM 2026-07-09 指出 SC 甜蜜點為 **2~3K** (非 2~4K),2~3K 為「防止閃發氣體」的最佳區間。

### 3.3 蒸發器溫差 TD<sub>evap</sub>

**熱力學定義**: 庫內回風空氣溫度與飽和蒸發溫度的差值 (又稱「名義溫差」)。

$$\text{TD}_{evap} = T_{air\text{-}in} - T_E \quad [K]$$

其中:
- $T_{air\text{-}in}$ = 進入蒸發器的回風空氣溫度
- $T_E$ = 飽和蒸發溫度 (= `EV-in` 近似)

**無壓力計時的工程近似**:

$$\text{TD}_{evap} \approx T_F - T_{EV\text{-}in} = \text{F} - \text{EV-in}$$

**近似根據**:
- $T_F$ ≈ $T_{air\text{-}in}$:在風冷系統穩定運轉時,冷凍庫中心溫度高度趨近於進入蒸發器的回風溫度
- $T_{EV\text{-}in}$ ≈ $T_E$:蒸發器入口管溫近似飽和蒸發溫度

**判定區間**:

| 區間 | TD<sub>evap</sub> | 判定 | 物理解釋 |
|------|-------------------|------|---------|
| 換熱不足 | < 5 K | **低溫差** | 鰭片結霜平衡點,設計較保守 / 換熱面積偏大 |
| **甜蜜點** | **5 ~ 10 K** | **OK** | 蒸發器利用率佳,溫度場分佈正常 |
| 過冷卻 | > 10 K | **高溫差** | 蒸發器面積不足 / 風量不足 / 冷媒分配不均 |

**設計含意**:
- 較低的 TD (4.8K) 能**減緩鰭片結霜速度**,並縮小冷凍室內部溫度分佈不均
- 較高的 TD (> 10K) 通常代表設計瓶頸,需重新檢視蒸發器規格

### 3.4 KPI 判定矩陣 (整體判定)

| SH<sub>evap</sub> | SC | TD<sub>evap</sub> | 整體判定 |
|-------------------|-----|-------------------|---------|
| > 5K (不足) | < 2K (不足) | < 5K (不足) | **系統性欠充** |
| 1~3K (OK) | 2~3K (OK) | 5~10K (OK) | **甜蜜點 (量產基準)** |
| < 1K (過充) | > 5K (過充) | > 10K (過冷) | **系統性過充** |
| 其他組合 | | | **單項偏移,需個別分析** |

### 3.5 KPI 計算的採樣優先序

| 優先 | 指標 | 理由 |
|------|------|------|
| 1 | **SC** | 最純粹的充填量信號,不受 ON 時間影響,變動最小 |
| 2 | **TD<sub>evap</sub>** | 蒸發器換熱指標,但受環境溫度影響大 |
| 3 | **SH<sub>evap</sub>** | 末段 SH 趨近 0 (穩態特徵) |

> ⚠ **重要陷阱**: ON 段末 10 分鐘 SH<sub>evap</sub> 趨近 0 是正常穩態特徵,不是過充。
> SH<sub>evap</sub> 判定應看 **ON 段全程平均** 或以 **啟動後 3~5 分鐘** 的瞬態值來補充說明。

### 3.6 次要 KPI (工程參考指標)

> **設計哲學**: 「製冷 KPI」判定系統狀態是否在甜蜜區;**「次要 KPI」** 判定系統是否有其他風險 (油溫劣化 / 結露風險)。
> 兩者性質不同: 製冷 KPI 可適度偏離,次要 KPI 是「輔助參考」的數值。

#### 3.6.1 吐出溫度 T<sub>Dis,max</sub>

**熱力學與工程定義**: 排氣管表面溫度 (距離壓縮機出口 6 吋處量測) 反映壓縮機熱負荷。

**危害機制**:
- 排氣管路溫度過高 → 曲軸箱內冷凍機油溫度上升
- 油溫 **> 148°C** → 冷凍油發生 **碳化 (Carbonization) 與熱分解**
- 碳化油沾黏並毀損排氣閥片 (Discharge Valve),磨損顆粒加速運轉件損壞

**溫差關係**: 排氣管表面溫度與曲軸箱內部油溫存在約 **10~23 K** 的溫差。

**極限值**: **絕對不可超過 107°C** (距離壓縮機出口 6 吋處的管表實測溫度)

**計算公式**:

$$T_{Dis,max} = \max(Dis) \quad [{}^\circ C]$$

**取樣規則** (與甜蜜點 KPI 不同):
- 取**整段最大值** (不限定 ON 段末 10 分鐘)
- 包含啟動瞬間 / OFF 瞬間 / 全段所有記錄點
- 計算環境:`defrost=False` 不排除除霜段 (因為排氣溫度需看真實最惡工況)

**判定**:

| 區間 | T<sub>Dis,max</sub> | 判定 | 處置 |
|------|---------------------|------|------|
| 安全 | < 95°C | **OK** | 量產基準,設計餘量足夠 |
| 邊界 | 95~107°C | **邊界** | 需注意,量產公差鎖嚴 |
| **絕對不可** | **> 107°C** | **NG** | **不可量產**,需降冷媒 / 換壓縮機 |

**物理解釋**:
- **< 95°C**: 設計餘量足夠,含環境溫度 ±5°C 漂移
- **95~107°C**: 在安全邊界內,但接近極限,若環境溫度再升高可能 NG
- **> 107°C**: 油溫有劣化風險,不可接受

#### 3.6.2 吸氣過熱度 SH<sub>suction</sub>

**熱力學定義**: 進入壓縮機前的冷媒溫度與飽和蒸發溫度的差值。

$$SH_{suction} = T_{Suction} - T_E \quad [K]$$

**無壓力計時的工程近似**:

$$SH_{suction} \approx T_{Suction} - T_{EV\text{-}in} = \text{Suction} - \text{EV-in}$$

**取樣規則**:
- **ON 段末 10 分鐘** (與 SH<sub>evap</sub> 一致)
- 取正數值 (Suction 物理上必大於 EV-in,若負值代表異常)

**判定**:

| 區間 | SH<sub>suction</sub> | 判定 | 含意 |
|------|----------------------|------|------|
| 不足 | < 5 K | **回熱不足** | SLHX 設計偏小,可能結露 |
| **甜蜜區** | **5 ~ 30 K** | **OK** | 回熱換熱器設計合理 |
| 過熱 | 30~50 K | **邊界** | 高過熱,體積效率下降 |
| 異常 | > 50 K | **過熱過量** | SLHX 過長,需重新設計 |

> **注**: NLM 提到 SH<sub>suction</sub> 在帶 SLHX (suction-liquid heat exchanger) 的系統中可達 **53.4K** (範例值),這個量級是正常的,代表回熱設計將冷凝器熱量傳給吸氣管。**沒有 SLHX 的系統 SH<sub>suction</sub> 較低 (約 5~15K)**。

**與 SH<sub>evap</sub> 的差異**:
- SH<sub>evap</sub> = T<sub>evap-out</sub> - T<sub>E</sub>: 蒸發器出口過熱度
- SH<sub>suction</sub> = T<sub>Suction</sub> - T<sub>E</sub>: 壓縮機入口過熱度
- 差值 = SH<sub>suction</sub> - SH<sub>evap</sub> = T<sub>Suction</sub> - T<sub>evap-out</sub> = **吸氣管回熱量** (SLHX 或環境回熱)

#### 3.6.3 吸入管防結露檢查 (Anti-Sweating Check)

**物理問題**: 亞熱帶高濕環境 (30°C / 85% RH) 下,吸入管外表面溫度若低於環境露點,會發生管表結露,造成:
- 外觀品質問題 (水滴)
- 底盤腐蝕
- 電氣件損壞
- **結露潛熱透過管壁侵入製冷系統,惡化 COP**

**判定規則**: **吸入管外表面溫度 T<sub>sp,outer</sub> 必須 ≥ 環境露點 T<sub>dew</sub>**

**露點溫度計算** (Magnus 近似公式):

$$T_{dew} = \frac{b \cdot \gamma(T,RH)}{a - \gamma(T,RH)}$$

其中:
- $\gamma(T,RH) = \frac{a \cdot T}{b + T} + \ln(RH/100)$
- $a = 17.625$, $b = 243.04$ (Magnus 常數,適用 -40°C ~ 50°C)
- $T$ = 環境溫度 (°C), $RH$ = 相對濕度 (%)

**CNS 2062 標準工況**: **30°C / 85% RH → T<sub>dew</sub> = 27.2°C**

**計算公式**:

$$T_{sp,outer} \approx T_{Suction} \quad (簡化版,未含管外絕緣)$$
$$\Delta T_{safety} = T_{Suction} - T_{dew} \quad [K]$$

**判定**:

| 區間 | ΔT<sub>safety</sub> | 判定 | 處置 |
|------|---------------------|------|------|
| 安全 | > 3 K | **OK** | 安全裕度足夠,管路乾燥 |
| 邊界 | 0~3 K | **邊界** | 接近結露,需加管外絕緣 |
| **絕對不可** | **< 0 K** | **NG** | **會結露**,需增加 SLHX 長度或加絕緣 |

**工程處置**:
- 若 ΔT<sub>safety</sub> < 0:增加 SLHX 焊接長度 L 或優化總傳熱係數 K<sub>cs</sub>
- 若 ΔT<sub>safety</sub> 0~3K:加管外絕緣 (Armaflex) 或在 SLHX 加散熱
- 若 T<sub>Suction</sub> 受限於高 SH<sub>suction</sub>:在 SLHX 之後加旁通

**注**: 本簡化版用 T<sub>Suction</sub> 作為管外表面溫度近似。嚴格定義需考慮管外絕緣、對流係數與輻射,實務差異 ±1K。

### 3.7 指標分類總覽

| 類別 | 指標 | 單位 | 公式 | 取樣 |
|------|------|------|------|------|
| **製冷 KPI** | SH<sub>evap</sub> | K | EV-out − EV-in | ON 段末 10 分鐘 |
| **製冷 KPI** | SC | K | COND-mid − COND-out | ON 段末 10 分鐘 |
| **製冷 KPI** | TD<sub>evap</sub> | K | F − EV-in | ON 段末 10 分鐘 |
| **次要 KPI** | T<sub>Dis,max</sub> | °C | max(Dis) | **整段最大值** |
| **次要 KPI** | SH<sub>suction</sub> | K | Suction − EV-in | ON 段末 10 分鐘 |
| **次要 KPI** | ΔT<sub>safety</sub> | K | Suction − T<sub>dew</sub> | ON 段末 10 分鐘 |
| **環境依賴** | T<sub>dew</sub> | °C | Magnus 公式 | 需 env_temp + RH |

---

## 4. 報告 4 大項結構

報告統一以 Markdown 為主儲存檔,HTML 為輔。

### 4.1 報告骨架

```markdown
# {機種型號} {測試主題} 報告 (v{版本}, {YYYY-MM-DD})

> **作者**: 三寶
> **資料來源**: {CSV 檔案路徑}
> **分析方法**: 本規範 (compressor_kpi_calculate)

---

## 一、標題 (Cover)

### 1.1 機種基本資料

| 項目 | 值 |
|------|-----|
| 機種型號 | SR-XXXXXX |
| 容量 (總容積) | XXX L |
| 長 × 寬 × 高 | XXXX × XXXX × XXXX mm |
| 壓縮機型號 | XXXXXX |
| 冷媒 / 充填量 | R600a XX g |
| 測試日期 | YYYY-MM-DD ~ YYYY-MM-DD |
| 測試條件 (環境溫度) | XX°C / XX% RH |
| 樣機編號 | #X |

### 1.2 測試條件

- **採樣頻率**: 每 {X} 秒/筆,共 {X} 筆
- **測試時長**: {X} 小時 {X} 分鐘
- **ON/OFF 循環**: {X} cycles (ON 平均 {X} min / OFF 平均 {X} min)
- **除霜段**: {X} 段 (共 {X} 分鐘,佔 {X}%)
- **分析方法**: 本規範 §1~§3 (csv 路徑: {path})

---

## 二、8 個溫度點統計結果

### 2.1 取值範圍

- 不含除霜段: ✓ ({X} 段排除)
- 穩定循環段: {X} cycles (CV ≤ 20%)
- 取樣規則: ON 段末 10 分鐘 (樣本數: {X} 點)

### 2.2 統計表

| 溫度點 | 平均 (°C) | 最大 (°C) | 最小 (°C) | 標準差 (°C) |
|--------|----------|----------|----------|------------|
| F (冷凍庫) | XX.X | XX.X | XX.X | X.XX |
| R (冷藏庫) | XX.X | XX.X | XX.X | X.XX |
| EV-in | XX.X | XX.X | XX.X | X.XX |
| EV-out | XX.X | XX.X | XX.X | X.XX |
| COND-mid | XX.X | XX.X | XX.X | X.XX |
| COND-out | XX.X | XX.X | XX.X | X.XX |
| Dis | XX.X | XX.X | XX.X | X.XX |
| Suction | XX.X | XX.X | XX.X | X.XX |

---

## 三、製冷 KPI

### 3.1 計算結果

| KPI | 計算式 | 實測值 | 目標值 (甜蜜點) | 判定 |
|-----|--------|--------|----------------|------|
| SH<sub>evap</sub> | EV-out − EV-in (不取絕對值) | X.XX K | 1 ~ 3 K | [OK / 不足 / 過充] |
| SC | COND-mid − COND-out | X.XX K | 2 ~ 3 K | [OK / 過冷不足 / 過冷過量] |
| TD<sub>evap</sub> | F − EV-in | X.XX K | 5 ~ 10 K | [OK / 不足 / 過冷] |

### 3.2 多段比較表 (若有)

| Cycle | ON 段長 | \|SH\| | \|SC\| | TD | W 平均 | Dis 平均 |
|-------|---------|--------|--------|-----|--------|----------|
| 1 | XX 點 | X.XX | X.XX | X.XX | XX.X | XX.X |
| 2 | XX 點 | X.XX | X.XX | X.XX | XX.X | XX.X |
| ... | ... | ... | ... | ... | ... | ... |
| 平均 | | X.XX | X.XX | X.XX | XX.X | XX.X |

### 3.3 物理意義說明

{針對本次實測值的物理含義解釋,參考 §3.4 判定矩陣}

---

## 四、分析結果

### 4.1 NotebookLM 諮詢 (若有)

**問題**: {本次提交給 NLM 的問題}

**NLM 筆記本**: 53b2c193-1037-42cc-bd51-4820d98ec2eb (冰箱製冷原理與計算)

**完整回覆**:

> {NLM 回覆完整原文}

**NLM 出處**: {引用編號與來源檔名}

---

## 五、附錄

### A. 圖表清單

- `figures/01_timeseries.png` — {說明}
- `figures/02_temperature_8pts.png` — 8 溫度點時序
- `figures/03_kpi_cycles.png` — KPI 各 cycle 對比

### B. 數據檔

- `{csv_filename}` — 原始 {X} 筆資料
- `csv/kpi_summary.json` — KPI 結構化結果

### C. 參考來源

- NotebookLM 冰箱製冷原理與計算 (53b2c193-...)
- 本規範: `skills/compressor_kpi_calculate/SKILL.md`
- 過往案例: {如有相關歷史報告}
```

### 4.2 4 大項檢查清單

| 大項 | 必要內容 | 檢核 |
|------|---------|------|
| **一、標題** | 機種資料 (容量/尺寸/壓縮機/冷媒量) + 測試日期 | ✓ |
| **二、8 溫度點統計** | 8 點 × 4 統計項 = 32 個數字 | ✓ |
| **三、製冷 KPI** | 3 KPI × (計算式/實測/目標/判定) = 12 個欄位 | ✓ |
| **四、分析結果** | NLM 諮詢 (若有) + 三寶自行分析 | ✓ |

---

## 5. 與 test-analyzer 的關係

| 項目 | test-analyzer | compressor_kpi_calculate |
|------|---------------|--------------------------|
| **範圍** | PD / CTN / EF 三種 CNS 2062 測試 | 製冷 KPI (8 溫度點 + SH/SC/TD) |
| **輸入** | GX20 CSV (F, R, V, I, W) | GX20 CSV (8 溫度點 + V/I/W) |
| **計算內容** | 冷速/儲藏溫度/能耗 + EF | 8 點統計 + 製冷 KPI 判定 |
| **採樣規則** | 整段平均 + 穩定段 | **ON 段末 10 分鐘** (硬規則) |
| **整合** | 產 XLSX 多分頁報告 | 產 Markdown 報告 (可嵌入 XLSX) |

**互補關係**: test-analyzer 處理「系統級」效能 (冷速、能耗、儲藏溫度);
compressor_kpi_calculate 處理「製冷循環級」KPI (充填量甜蜜點、過熱/過冷度)。

兩者可並用於同一份報告:
- test-analyzer: §能耗章節 (EF/24h kWh/PD/CTN)
- compressor_kpi_calculate: §製冷 KPI 章節 (8 點統計 + SH/SC/TD)

---

## 6. CLI 用法

### 6.1 計算 KPI

```bash
cd /home/bt994846/.openclaw/workspace-three

python3 skills/compressor_kpi_calculate/scripts/kpi_calc.py \
  --csv "/path/to/test_record.csv" \
  --output-dir "outputs/{MODEL}_kpi_{DATE}/"
```

### 6.2 產報告

```bash
python3 skills/compressor_kpi_calculate/scripts/build_report.py \
  --csv "/path/to/test_record.csv" \
  --model "SR-XXXXXX" \
  --capacity 580 \
  --dimensions "1830x720x740" \
  --compressor "TKF100E23DAG" \
  --refrigerant "R600a" \
  --charge 78 \
  --test-date "2026-07-06" \
  --env-temp 30 \
  --output "data/models/{MODEL}/12_簡報與決策/{MODEL}_KPI報告_v1_{YYYY-MM-DD}.md"
```

### 6.3 Python API

```python
from skills.compressor_kpi_calculate.scripts.kpi_calc import (
    load_test_csv, calc_8pt_stats, calc_kpi
)

df = load_test_csv("test.csv")
stats = calc_8pt_stats(df)        # 8 點 × 4 統計
kpi = calc_kpi(df)                # SH_evap / SC / TD_evap
report = generate_report(df, meta={...})
```

---

## 7. 已知限制 / 假設

| 項目 | 限制 |
|------|------|
| 飽和溫度 | SH<sub>evap</sub> 用 EV-in 代替 T<sub>E</sub>;SC 用 COND-mid 代替 T<sub>C</sub>;TD<sub>evap</sub> 用 F − EV-in;嚴格定義需壓力計 (NLM 交叉驗證 2026-07-09) |
| 環境溫度 | 環境 ±0.5°C 漂移會影響 TD<sub>evap</sub> 判定 ±0.5K |
| 變頻壓縮機 | 60W 滿載下 COND-mid 翻轉為過冷段 (物理現象,非探頭錯誤) |
| 製冷劑類型 | 預設 R600a;若 R134a/R290 需重新校正 SH/SC 目標值 |
| 多壓縮機 | 本規範僅適用單壓縮機系統;雙壓縮機需獨立分析 |

---

## 8. 參考來源

- 本規範: `skills/compressor_kpi_calculate/SKILL.md`
- 計算公式細節: `references/kpi_formulas.md`
- 判定矩陣推導: `references/decision_matrix.md`
- NLM 整合方式: `references/nlm_integration.md`
- 範例報告: `examples/C58DV_77g_kpi_v1.md`
- 過往決策: `MEMORY.md` §冷媒充填 KPI 取樣硬規則 (2026-07-04)
- test-analyzer skill: `skills/test-analyzer/SKILL.md` (互補)

---

**版本**: v1.2.1 (2026-07-09 20:38 文件一致性修正完成)
**作者**: 三寶
**決策**: 大大 2026-07-09 08:20 建立,09:07 修正 KPI 公式,09:30 新增次要 KPI,16:43~20:38 修正文件一致性

**重大修訂記錄**:
- **v1.0** (2026-07-09 08:30): 初版,SC 用 `|COND-out − R|` (錯)
- **v1.1** (2026-07-09 09:30): 修正三大 KPI 公式,改用 NLM 交叉驗證後的熱力學嚴格定義 + 工程近似
- **v1.2** (2026-07-09 09:45): 新增 3 個極限 KPI (T<sub>Dis,max</sub> / SH<sub>suction</sub> / 防結露 ΔT<sub>safety</sub>),NLM 交叉驗證
- **v1.2.1** (2026-07-09 20:38): 文件一致性修正 — 取樣 5 → 10 分鐘、TD_evap 公式方向、SH_evap 不取絕對值、SC 公式舊版殘留清理、版本聲明統一。詳見 `references/content_audit_2026-07-09.md`