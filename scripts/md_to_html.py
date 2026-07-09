#!/usr/bin/env python3
"""Markdown → HTML 轉換腳本 (compressor_kpi_calculate 規範)

讀入 `report_template.md` 產出的 .md 報告,套用 `report_template.html` 樣板,
產出對應的 .html 版本。

特色:
- 保留 markdown 內嵌的 <sub>/<sup> HTML
- 自動把 KPI 判定詞套色 (OK=綠 / 邊界=橘 / NG=紅 / N/A=灰)
- 自動偵測副檔名 .md 對應 .html

CLI:
    python3 md_to_html.py INPUT.md [OUTPUT.html]
    python3 md_to_html.py INPUT.md --title "自訂標題"

關鍵判定詞映射:
  - "過充", "NG", "邊界", "需改善", "異常", "負值" → .verdict-warn (橘)
  - "過冷過量", "油焦化", "碳化", "結露" → .verdict-ng (紅)
  - "甜蜜點", "OK", "合格", "通過", "安全", "正常" → .verdict-ok (綠)
  - "N/A", "nan" → .verdict-na (灰斜體)
"""
import argparse
import re
import sys
from pathlib import Path
from datetime import datetime

try:
    import markdown as md_lib
except ImportError:
    print("[ERROR] 缺少 markdown 套件,請 pip install markdown", file=sys.stderr)
    sys.exit(1)


# ---- KPI 判定詞映射 -------------------------------------------------------
# 規則: 從左到右匹配, 第一個命中決定顏色 class
# 注意: NG (紅) 要比 warn (橘) 先匹配,避免「過充」在 NG 之前被誤判
VERDICT_KEYWORDS = [
    # 紅 - 絕對 NG / 危險
    (r'\b(過熱過量|過充過量|碳化|油焦化|會結露|不合格|不安全)\b', 'verdict-ng'),
    (r'(絕對不可|無法接受|超限)', 'verdict-ng'),
    # 橘 - 需注意 / 邊界 / 異常
    (r'\b(NG|邊界|需改善|異常|過冷不足|過充|低溫差|過熱|警示|負值)\b', 'verdict-warn'),
    (r'(注意|警戒|邊界值|偏低|偏高)', 'verdict-warn'),
    # 灰 - N/A / 推算 / 不適用
    (r'\b(N/A|N\/A|nan|NaN|不適用|無法判定|推算)\b', 'verdict-na'),
    # 綠 - 通過 / 甜蜜點 / 安全 (放最後,避免誤判)
    (r'\b(甜蜜點|OK|合格|通過|安全|正常|穩態特徵|設計餘量足夠)\b', 'verdict-ok'),
    (r'(命中|達成|驗證成功)', 'verdict-ok'),
]

VERDICT_CLASS_MAP = {
    'verdict-ok':   '#2e7d32',
    'verdict-warn': '#e65100',
    'verdict-ng':   '#c62828',
    'verdict-na':   '#757575',
}


def highlight_verdict_html(text: str) -> str:
    """在已經是 HTML 標籤的文字中,給 KPI 判定詞加 <span class>。

    為了不破壞現有的 <sub>/<sup> 結構,我們用「行內字串」匹配取代正則
    (不能用 re.sub 處理已含 HTML 標籤的內容,會把 <sub> 也替換掉)。

    為了避免在 <sub>/<sup>/<code>/表格標題 等位置染色,只處理粗體 **..** 內容。
    """
    def repl_bold(m: re.Match) -> str:
        inner = m.group(1)
        # 已含 HTML 標籤就不動
        if '<' in inner and '>' in inner:
            return m.group(0)
        # 找判定詞,只在第一次命中時套色
        for kw_re, cls in VERDICT_KEYWORDS:
            mw = re.search(kw_re, inner)
            if mw:
                # 整段粗體換成帶 class 的 span
                return f'<strong class="{cls}">{inner}</strong>'
        return m.group(0)

    # 只處理 **word** 內含判定詞的情況
    return re.sub(r'\*\*([^*]+)\*\*', repl_bold, text)


def render_body(md_text: str) -> str:
    """Markdown → HTML body,含判定詞著色。"""
    # 把 KPI 判定詞的 **xxx** 上色 (必須在 md_lib 處理之前)
    md_text_colored = highlight_verdict_html(md_text)

    html_body = md_lib.markdown(
        md_text_colored,
        extensions=['tables', 'fenced_code', 'sane_lists', 'nl2br'],
        output_format='html5',
    )
    return html_body


def load_template(template_path: Path, title: str) -> str:
    return template_path.read_text(encoding='utf-8').replace('{TITLE}', title)


def main() -> int:
    parser = argparse.ArgumentParser(description="Markdown → HTML 報告轉換")
    parser.add_argument("input", help="輸入 Markdown 報告檔 (.md)")
    parser.add_argument("-o", "--output", help="輸出 HTML 檔 (預設: <input>.html)")
    parser.add_argument("--title", help="HTML <title> (預設: 取第一個 H1)")
    parser.add_argument("--template", help="自訂 HTML 樣板路徑")
    parser.add_argument("--date", help="頁尾日期 (預設: 今天)")
    args = parser.parse_args()

    in_path = Path(args.input)
    if not in_path.exists():
        print(f"[ERROR] 找不到輸入: {in_path}", file=sys.stderr)
        return 2

    # 預設樣板
    skill_dir = Path(__file__).resolve().parent.parent
    template_path = Path(args.template) if args.template \
        else skill_dir / "templates" / "report_template.html"
    if not template_path.exists():
        print(f"[ERROR] 找不到樣板: {template_path}", file=sys.stderr)
        return 2

    out_path = Path(args.output) if args.output \
        else in_path.with_suffix('.html')
    out_path.parent.mkdir(parents=True, exist_ok=True)

    md_text = in_path.read_text(encoding='utf-8')

    # 取標題: 預設用第一個 H1
    if args.title:
        title = args.title
    else:
        m = re.search(r'^#\s+(.+)', md_text, re.MULTILINE)
        title = m.group(1).strip() if m else in_path.stem

    # 取頁尾日期
    date_str = args.date or datetime.now().strftime('%Y-%m-%d %H:%M')

    body_html = render_body(md_text)
    template = load_template(template_path, title)
    final = template.replace('{BODY}', body_html).replace('{DATE}', date_str)

    out_path.write_text(final, encoding='utf-8')

    print(f"[OK] {in_path.name} → {out_path.name}")
    print(f"     (size: {len(final):,} bytes,判定詞著色啟用)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
