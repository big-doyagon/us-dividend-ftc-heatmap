# 米国株配当・外国税額控除ヒートマップ

給与の額面年収を横軸、年間の米国株配当（税引前）を縦軸にして、米国源泉税のうち日本の外国税額控除で当年回収できる割合を可視化する Streamlit アプリです。

## 起動

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

## 主な機能

- 0〜100%の固定スケールで表示するインタラクティブなヒートマップ
- 2026年分（既定）と2025年分の切替
- 総合課税と申告分離課税の比較
- 米国源泉税率、社会保険料、その他所得控除、住宅ローン控除等の調整
- 所得税・復興特別所得税・住民税ごとの推計限度額と使用額
- 任意の1点の計算内訳
- 現在のヒートマップ条件をCSV出力

## 計算モデル

所得税の外国税額控除限度額は、次の式を中心に概算しています。

```text
所得税額 × 調整国外所得金額 ÷ 所得総額
```

復興特別所得税にも同じ按分率を適用します。住民税を含める場合は、標準的な限度額合計として所得税の控除限度額の30%を加えます。米国源泉税は初期値10%です。

## 重要な前提と限界

- 日本居住の個人で、所得は給与と米国株配当のみを想定しています。
- 課税口座で配当を受け取り、確定申告する前提です。NISAや申告不要は対象外です。
- 前3年の控除余裕額・限度超過額の繰越は計算しません。
- 外国株配当には日本の配当控除を適用しません。
- 給与所得控除表の細かな丸め、社会保険料の標準報酬月額・賞与上限、所得金額調整控除、自治体ごとの住民税額などを簡略化しています。
- 社会保険料は「給与年収×率（初期値14.5%）」を上限付きで推計します。必ず源泉徴収票の実額に合わせて調整してください。
- 税務申告用の計算書ではありません。実際の申告は税務署または税理士へ確認してください。

## テスト

```bash
python -m unittest discover -s tests -v
```

## 一次資料

- [国税庁 No.1240 居住者に係る外国税額控除](https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1240.htm)
- [国税庁 外国税額控除を受けられる方へ（居住者用・令和7年分）](https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2025/pdf/040.pdf)
- [国税庁 令和8年4月 源泉所得税の改正のあらまし](https://www.nta.go.jp/publication/pamph/gensen/2026kaisei.pdf)
- [国税庁 No.2260 所得税の税率](https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2260.htm)
- [IRS Tax Treaty Table 1](https://www.irs.gov/pub/irs-lbi/tax-treaty-table-1.pdf)
- [岡山市 外国税額控除](https://www.city.okayama.jp/kurashi/0000005504.html)

