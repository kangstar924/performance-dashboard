import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="성과급 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

GRADE_ORDER = ["S", "A", "B", "C"]
GRADE_COLORS = {"S": "#10b981", "A": "#3b82f6", "B": "#f59e0b", "C": "#ef4444"}


@st.cache_data
def load_data() -> pd.DataFrame:
    data_dir = Path(__file__).parent
    excel_files = list(data_dir.glob("*.xlsx"))
    if not excel_files:
        st.error("엑셀 파일을 찾을 수 없습니다. `성과급데이터.xlsx`를 앱과 같은 폴더에 넣어주세요.")
        st.stop()

    df = pd.read_excel(excel_files[0])
    df.columns = [
        "사원번호",
        "이름",
        "직함",
        "부서",
        "연봉",
        "KPI_달성도",
        "프로젝트_완수율",
        "MBO_목표_달성도",
        "역량_평가_점수",
        "성과_평가_등급",
    ]
    df["연봉_억원"] = df["연봉"] / 100_000_000
    df["종합_성과점수"] = (
        df["KPI_달성도"] * 0.35
        + df["프로젝트_완수율"] * 0.25
        + df["MBO_목표_달성도"] * 0.25
        + df["역량_평가_점수"] * 5
    )
    return df


def format_won(value: float) -> str:
    return f"{value:,.0f}원"


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.header("필터")
    departments = st.sidebar.multiselect(
        "부서",
        options=sorted(df["부서"].unique()),
        default=sorted(df["부서"].unique()),
    )
    positions = st.sidebar.multiselect(
        "직함",
        options=sorted(df["직함"].unique()),
        default=sorted(df["직함"].unique()),
    )
    grades = st.sidebar.multiselect(
        "성과 등급",
        options=GRADE_ORDER,
        default=GRADE_ORDER,
    )

    filtered = df[
        df["부서"].isin(departments)
        & df["직함"].isin(positions)
        & df["성과_평가_등급"].isin(grades)
    ]
    return filtered


def render_kpi_cards(df: pd.DataFrame) -> None:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("총 인원", f"{len(df)}명")
    col2.metric("평균 연봉", format_won(df["연봉"].mean()))
    col3.metric("평균 KPI 달성도", f"{df['KPI_달성도'].mean():.1f}%")
    col4.metric("평균 종합 성과점수", f"{df['종합_성과점수'].mean():.1f}")


def render_charts(df: pd.DataFrame) -> None:
    left, right = st.columns(2)

    with left:
        dept_counts = (
            df.groupby("부서", as_index=False)
            .size()
            .rename(columns={"size": "인원"})
            .sort_values("인원", ascending=True)
        )
        fig_dept = px.bar(
            dept_counts,
            x="인원",
            y="부서",
            orientation="h",
            title="부서별 인원",
            color="인원",
            color_continuous_scale="Blues",
        )
        fig_dept.update_layout(showlegend=False, coloraxis_showscale=False)
        st.plotly_chart(fig_dept, use_container_width=True)

    with right:
        grade_counts = (
            df["성과_평가_등급"]
            .value_counts()
            .reindex(GRADE_ORDER)
            .fillna(0)
            .reset_index()
        )
        grade_counts.columns = ["등급", "인원"]
        fig_grade = px.pie(
            grade_counts,
            names="등급",
            values="인원",
            title="성과 등급 분포",
            color="등급",
            color_discrete_map=GRADE_COLORS,
            category_orders={"등급": GRADE_ORDER},
        )
        st.plotly_chart(fig_grade, use_container_width=True)

    left2, right2 = st.columns(2)

    with left2:
        fig_scatter = px.scatter(
            df,
            x="KPI_달성도",
            y="연봉_억원",
            color="성과_평가_등급",
            hover_data=["이름", "부서", "직함"],
            title="KPI 달성도 vs 연봉",
            color_discrete_map=GRADE_COLORS,
            category_orders={"성과_평가_등급": GRADE_ORDER},
        )
        fig_scatter.update_layout(yaxis_title="연봉 (억원)")
        st.plotly_chart(fig_scatter, use_container_width=True)

    with right2:
        dept_perf = (
            df.groupby("부서", as_index=False)[
                ["KPI_달성도", "프로젝트_완수율", "MBO_목표_달성도"]
            ]
            .mean()
            .sort_values("KPI_달성도", ascending=False)
        )
        fig_perf = go.Figure()
        for metric, color in [
            ("KPI_달성도", "#3b82f6"),
            ("프로젝트_완수율", "#10b981"),
            ("MBO_목표_달성도", "#8b5cf6"),
        ]:
            fig_perf.add_trace(
                go.Bar(
                    name=metric.replace("_", " "),
                    x=dept_perf["부서"],
                    y=dept_perf[metric],
                    marker_color=color,
                )
            )
        fig_perf.update_layout(
            title="부서별 성과 지표 평균",
            barmode="group",
            yaxis_title="달성도 (%)",
        )
        st.plotly_chart(fig_perf, use_container_width=True)

    top_df = df.nlargest(10, "종합_성과점수")[
        ["이름", "부서", "직함", "종합_성과점수", "성과_평가_등급"]
    ]
    fig_top = px.bar(
        top_df,
        x="종합_성과점수",
        y="이름",
        orientation="h",
        color="성과_평가_등급",
        title="종합 성과 상위 10명",
        color_discrete_map=GRADE_COLORS,
        category_orders={"성과_평가_등급": GRADE_ORDER},
        hover_data=["부서", "직함"],
    )
    fig_top.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig_top, use_container_width=True)


def render_table(df: pd.DataFrame) -> None:
    st.subheader("상세 데이터")
    search = st.text_input("이름 또는 사원번호 검색", placeholder="예: E1001 또는 신지민")
    display_df = df.copy()
    if search:
        mask = display_df["이름"].str.contains(search, case=False, na=False) | display_df[
            "사원번호"
        ].str.contains(search, case=False, na=False)
        display_df = display_df[mask]

    st.dataframe(
        display_df[
            [
                "사원번호",
                "이름",
                "직함",
                "부서",
                "연봉",
                "KPI_달성도",
                "프로젝트_완수율",
                "MBO_목표_달성도",
                "역량_평가_점수",
                "성과_평가_등급",
                "종합_성과점수",
            ]
        ].sort_values("종합_성과점수", ascending=False),
        use_container_width=True,
        hide_index=True,
        column_config={
            "연봉": st.column_config.NumberColumn("연봉(원)", format="%d"),
            "KPI_달성도": st.column_config.NumberColumn("KPI 달성도(%)", format="%.2f"),
            "프로젝트_완수율": st.column_config.NumberColumn("프로젝트 완수율(%)", format="%.2f"),
            "MBO_목표_달성도": st.column_config.NumberColumn("MBO 달성도(%)", format="%.2f"),
            "역량_평가_점수": st.column_config.NumberColumn("역량 평가", format="%.2f"),
            "종합_성과점수": st.column_config.NumberColumn("종합 성과점수", format="%.2f"),
        },
    )


def main() -> None:
    st.title("📊 성과급 대시보드")
    st.caption("직원 성과·연봉 데이터를 한눈에 확인하세요.")

    df = load_data()
    filtered_df = apply_filters(df)

    if filtered_df.empty:
        st.warning("선택한 필터 조건에 맞는 데이터가 없습니다.")
        return

    render_kpi_cards(filtered_df)
    st.divider()
    render_charts(filtered_df)
    st.divider()
    render_table(filtered_df)


if __name__ == "__main__":
    main()
