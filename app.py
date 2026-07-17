from __future__ import annotations

import io

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tax_model import ModelAssumptions, estimate_foreign_tax_credit


st.set_page_config(
    page_title="米国株配当・外国税額控除ヒートマップ",
    page_icon="🇺🇸",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1440px;}
      [data-testid="stMetric"] {
        background: linear-gradient(145deg, #ffffff 0%, #f7faf9 100%);
        border: 1px solid #dfe8e4;
        border-radius: 14px;
        padding: 1rem 1.1rem;
      }
      [data-testid="stMetricValue"] {color: #12372a;}
      .eyebrow {color: #2f6f59; font-weight: 700; letter-spacing: .08em; font-size: .82rem;}
      .subtle {color: #5c6f67; font-size: .95rem;}
      .formula {
        border-left: 4px solid #2f8f68; background: #f3f8f6;
        padding: .8rem 1rem; border-radius: 0 10px 10px 0;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def yen(value: float) -> str:
    return f"¥{value:,.0f}"


def man_yen(value: float) -> str:
    return f"{value / 10_000:,.1f}万円"


def filing_label(value: str) -> str:
    return {
        "separate": "申告分離課税（上場株式等）",
        "comprehensive": "総合課税",
    }[value]


@st.cache_data(show_spinner=False)
def build_grid(
    salary_min_man: float,
    salary_max_man: float,
    dividend_min_man: float,
    dividend_max_man: float,
    grid_size: int,
    assumptions: ModelAssumptions,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    salaries = np.linspace(salary_min_man, salary_max_man, grid_size) * 10_000
    dividends = np.linspace(dividend_min_man, dividend_max_man, grid_size) * 10_000
    recovery = np.empty((grid_size, grid_size))
    credits = np.empty_like(recovery)
    withheld = np.empty_like(recovery)

    for row, dividend in enumerate(dividends):
        for col, salary in enumerate(salaries):
            result = estimate_foreign_tax_credit(salary, dividend, assumptions)
            recovery[row, col] = (
                result.recovery_rate * 100 if result.us_tax_withheld > 0 else np.nan
            )
            credits[row, col] = result.estimated_credit
            withheld[row, col] = result.us_tax_withheld
    return salaries, dividends, recovery, credits, withheld


with st.sidebar:
    st.header("計算条件")
    tax_year = st.selectbox(
        "対象年分",
        options=[2026, 2025],
        help="2026年分は令和8年度税制改正後の基礎控除・給与所得控除を反映しています。",
    )
    filing_method = st.radio(
        "配当の申告方式",
        options=["separate", "comprehensive"],
        format_func=filing_label,
        help="外国株配当には国内株の配当控除は使えない前提です。",
    )
    us_rate_pct = st.number_input(
        "米国源泉税率（%）",
        min_value=0.0,
        max_value=30.0,
        value=10.0,
        step=0.5,
        help="W-8BENが有効な一般的な米国上場株の配当は10%が目安です。実際の明細に合わせてください。",
    )
    include_resident_tax = st.toggle(
        "住民税の外国税額控除を含める",
        value=True,
        help="標準的な合計限度額（所得税の控除限度額×30%）で概算します。",
    )

    st.divider()
    st.subheader("所得控除の概算")
    social_rate_pct = st.slider(
        "社会保険料＝給与年収×率",
        min_value=0.0,
        max_value=25.0,
        value=14.5,
        step=0.5,
        format="%.1f%%",
    )
    social_cap_man = st.number_input(
        "社会保険料控除の上限（万円）",
        min_value=0.0,
        max_value=1_000.0,
        value=200.0,
        step=10.0,
        help="0にすると上限なし。実額は年齢・加入制度・地域・賞与等で変わります。",
    )
    other_deductions_man = st.number_input(
        "その他の所得控除（万円）",
        min_value=0.0,
        max_value=2_000.0,
        value=0.0,
        step=10.0,
        help="扶養、配偶者、生命保険料、iDeCo、医療費、寄附金など。基礎控除は自動計算です。",
    )
    other_tax_credits_man = st.number_input(
        "外税控除より前の税額控除等（万円）",
        min_value=0.0,
        max_value=2_000.0,
        value=0.0,
        step=5.0,
        help="住宅ローン控除などを概算入力。所得税の控除限度額を小さくする方向に働きます。",
    )

    st.divider()
    st.subheader("ヒートマップ範囲")
    salary_range = st.slider(
        "給与年収（万円）",
        min_value=0,
        max_value=5_000,
        value=(200, 2_000),
        step=50,
    )
    dividend_range = st.slider(
        "年間の米国配当・税引前（万円）",
        min_value=0,
        max_value=2_000,
        value=(10, 500),
        step=10,
    )
    grid_size = st.select_slider(
        "解像度",
        options=[25, 35, 45, 55, 65],
        value=45,
        format_func=lambda n: f"{n} × {n}",
    )

assumptions = ModelAssumptions(
    tax_year=tax_year,
    filing_method=filing_method,
    us_withholding_rate=us_rate_pct / 100,
    social_insurance_rate=social_rate_pct / 100,
    social_insurance_cap=social_cap_man * 10_000,
    other_income_deductions=other_deductions_man * 10_000,
    other_tax_credits=other_tax_credits_man * 10_000,
    include_resident_tax=include_resident_tax,
)

st.markdown('<div class="eyebrow">FOREIGN TAX CREDIT EXPLORER</div>', unsafe_allow_html=True)
st.title("米国株配当の外国税額控除ヒートマップ")
st.markdown(
    "給与年収と米国配当を動かして、米国で引かれた税金を**当年に何%控除できるか**を概算します。"
)
st.caption(
    "日本居住の給与所得者・課税口座・配当を確定申告する前提。税務申告には使えない簡易シミュレーションです。"
)

tab_map, tab_detail, tab_notes = st.tabs(["ヒートマップ", "1点の計算内訳", "前提・参考資料"])

with tab_map:
    salaries, dividends, recovery, credits, withheld = build_grid(
        salary_range[0],
        salary_range[1],
        dividend_range[0],
        dividend_range[1],
        grid_size,
        assumptions,
    )

    customdata = np.dstack((credits, withheld, np.maximum(withheld - credits, 0)))
    fig = go.Figure(
        data=go.Heatmap(
            x=salaries / 10_000,
            y=dividends / 10_000,
            z=recovery,
            zmin=0,
            zmax=100,
            colorscale=[
                [0.00, "#f2f4f3"],
                [0.20, "#dcebe4"],
                [0.45, "#9dceb8"],
                [0.70, "#4f9f7c"],
                [1.00, "#0c5c3d"],
            ],
            colorbar={"title": {"text": "回収率"}, "ticksuffix": "%"},
            customdata=customdata,
            hovertemplate=(
                "給与年収 %{x:,.0f}万円<br>"
                "米国配当 %{y:,.0f}万円<br>"
                "<b>推計回収率 %{z:.1f}%</b><br>"
                "推計控除額 ¥%{customdata[0]:,.0f}<br>"
                "米国源泉税 ¥%{customdata[1]:,.0f}<br>"
                "未回収 ¥%{customdata[2]:,.0f}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        height=650,
        margin={"l": 20, "r": 20, "t": 30, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#ffffff",
        xaxis={
            "title": "給与の額面年収（万円）",
            "showgrid": False,
            "ticks": "outside",
        },
        yaxis={
            "title": "年間の米国配当・税引前（万円）",
            "showgrid": False,
            "ticks": "outside",
        },
        font={"family": "Inter, Noto Sans JP, sans-serif", "color": "#20352d"},
        hoverlabel={"bgcolor": "white", "font_size": 13},
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption(
        "濃い緑ほど回収率が高く、100%は米国源泉税の全額が当年の控除枠内に収まる推計です。0万円配当の回収率は未定義です。"
    )

    records: list[dict[str, float | int | str]] = []
    for row, dividend in enumerate(dividends):
        for col, salary in enumerate(salaries):
            records.append(
                {
                    "対象年": tax_year,
                    "申告方式": filing_label(filing_method),
                    "給与年収_円": round(salary),
                    "米国配当_円": round(dividend),
                    "米国源泉税_円": round(withheld[row, col]),
                    "推計控除額_円": round(credits[row, col]),
                    "回収率_pct": (
                        round(recovery[row, col], 2)
                        if not np.isnan(recovery[row, col])
                        else ""
                    ),
                }
            )
    csv_buffer = io.StringIO()
    pd.DataFrame(records).to_csv(csv_buffer, index=False)
    st.download_button(
        "この条件のグリッドをCSVで保存",
        data=csv_buffer.getvalue().encode("utf-8-sig"),
        file_name="us_dividend_foreign_tax_credit_heatmap.csv",
        mime="text/csv",
    )

with tab_detail:
    st.subheader("任意の1点を確認")
    input_col1, input_col2 = st.columns(2)
    with input_col1:
        selected_salary_man = st.number_input(
            "給与の額面年収（万円）",
            min_value=0.0,
            max_value=100_000.0,
            value=600.0,
            step=10.0,
        )
    with input_col2:
        selected_dividend_man = st.number_input(
            "年間の米国配当・税引前（万円）",
            min_value=0.0,
            max_value=100_000.0,
            value=50.0,
            step=5.0,
        )

    result = estimate_foreign_tax_credit(
        selected_salary_man * 10_000,
        selected_dividend_man * 10_000,
        assumptions,
    )

    metric_cols = st.columns(4)
    metric_cols[0].metric(
        "推計回収率",
        f"{result.recovery_rate * 100:.1f}%" if result.us_tax_withheld else "—",
    )
    metric_cols[1].metric("米国源泉税", yen(result.us_tax_withheld))
    metric_cols[2].metric("推計控除額", yen(result.estimated_credit))
    metric_cols[3].metric("当年の未回収額", yen(result.unrecovered_tax))

    st.markdown(
        f"""
        <div class="formula">
          控除限度額の按分率 ＝ 調整国外所得（ここでは米国配当） ÷ 所得総額
          ＝ <strong>{result.foreign_income_ratio * 100:.2f}%</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left, right = st.columns(2)
    with left:
        st.markdown("#### 所得税の組み立て")
        income_rows = [
            ("給与収入", result.gross_salary),
            ("給与所得控除（概算）", -result.salary_income_deduction),
            ("給与所得", result.salary_income),
            ("米国配当（税引前）", result.gross_us_dividend),
            ("所得総額", result.total_income),
            ("基礎控除", -result.basic_deduction),
            ("社会保険料控除（概算）", -result.social_insurance_deduction),
            ("その他の所得控除", -result.other_income_deductions),
            ("総合課税の課税所得", result.taxable_general_income),
            ("分離課税の配当課税所得", result.taxable_separate_dividend),
            ("税額控除等適用後の所得税額", result.income_tax_for_limit),
        ]
        st.dataframe(
            pd.DataFrame(income_rows, columns=["項目", "金額"]).assign(
                金額=lambda frame: frame["金額"].map(yen)
            ),
            hide_index=True,
            width="stretch",
        )

    with right:
        st.markdown("#### 外国税額控除の内訳")
        credit_rows = [
            ("所得税", result.national_limit, result.national_credit),
            ("復興特別所得税", result.reconstruction_limit, result.reconstruction_credit),
            ("住民税", result.resident_limit, result.resident_credit),
            ("合計", result.national_limit + result.reconstruction_limit + result.resident_limit, result.estimated_credit),
        ]
        credit_df = pd.DataFrame(credit_rows, columns=["区分", "推計限度額", "今回使う額"])
        credit_df["推計限度額"] = credit_df["推計限度額"].map(yen)
        credit_df["今回使う額"] = credit_df["今回使う額"].map(yen)
        st.dataframe(credit_df, hide_index=True, width="stretch")
        st.caption("各区分の実際の税額や他の税額控除により、使える額はさらに小さくなることがあります。")

with tab_notes:
    st.subheader("このアプリが置いている前提")
    st.markdown(
        """
        - 日本の居住者で、所得は給与と米国株配当だけ。
        - 配当は課税口座で受け取り、確定申告に含める。NISA・申告不要は対象外。
        - 米国配当は、米国源泉税を引く前の円換算額を国外所得とする。
        - 外国株配当には日本の配当控除を適用しない。
        - 当年分のみを計算し、前3年の控除余裕額・限度超過額の繰越は含めない。
        - 住民税は標準的な限度額合計30%で概算し、自治体別の税額・他の控除は再現しない。
        - 給与所得控除表の細かな丸め、社会保険料の等級・上限、所得金額調整控除などは簡略化。
        """
    )

    st.warning(
        "年収と配当だけでは実際の控除額は確定しません。源泉徴収票、年間取引報告書、外国税の明細を用い、必要に応じて税務署または税理士へ確認してください。"
    )

    st.markdown("#### 計算の骨格")
    st.latex(
        r"\text{所得税の控除限度額}=\text{所得税額}\times"
        r"\frac{\text{調整国外所得金額}}{\text{所得総額}}"
    )
    st.markdown(
        "復興特別所得税も同じ比率で計算し、住民税を含める場合は所得税の控除限度額の30%を追加しています。"
    )

    st.markdown("#### 一次資料")
    st.markdown(
        """
        - [国税庁 No.1240 居住者に係る外国税額控除](https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1240.htm)
        - [国税庁 外国税額控除を受けられる方へ（居住者用・令和7年分）](https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2025/pdf/040.pdf)
        - [国税庁 令和8年4月 源泉所得税の改正のあらまし](https://www.nta.go.jp/publication/pamph/gensen/2026kaisei.pdf)
        - [国税庁 No.2260 所得税の税率](https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2260.htm)
        - [IRS Tax Treaty Table 1（米日条約の一般配当10%）](https://www.irs.gov/pub/irs-lbi/tax-treaty-table-1.pdf)
        - [岡山市 外国税額控除（住民税の説明）](https://www.city.okayama.jp/kurashi/0000005504.html)
        """
    )
