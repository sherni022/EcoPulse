
import streamlit as st
import pandas as pd
import plotly.express as px
import folium

from streamlit_folium import st_folium

import database
import intelligence


st.set_page_config(
    page_title="EcoPulse Sentinel",
    page_icon="🌱",
    layout="wide"
)

st.markdown("""
<style>
.stApp {
    background-color: #f4f8f5;
}
[data-testid="stSidebar"] {
    background-color: #102b25;
}
[data-testid="stSidebar"] * {
    color: white;
}
div[data-testid="stMetric"] {
    background: white;
    padding: 14px;
    border-radius: 12px;
    border: 1px solid #e0ebe2;
}
</style>
""", unsafe_allow_html=True)


database.init_db()

reports = database.get_reports()
df = pd.DataFrame(reports)
analysed = intelligence.analyse(reports)


with st.sidebar:
    st.title("🌱 EcoPulse")
    st.caption("Environmental Intelligence")

    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Submit Report",
            "Environmental Map",
            "Incident Tracker"
        ]
    )

    st.divider()
    st.caption("Hackathon prototype")


st.title("EcoPulse Sentinel")

st.caption(
    "Detect patterns. Identify monitoring gaps. "
    "Prioritise environmental action."
)


# ---------------- OVERVIEW ----------------

if page == "Overview":

    total = len(df)

    hotspots = (
        int(analysed.loc[
            analysed["cluster"] >= 0, "cluster"
        ].nunique())
        if total else 0
    )

    silent_zones = len(
        intelligence.detect_silent_zones(reports)
    )

    open_incidents = (
        int((df["status"] != "Resolved").sum())
        if total else 0
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Reports", total)
    c2.metric("Potential Hotspots", hotspots)
    c3.metric("Monitoring Gaps", silent_zones)
    c4.metric("Open Incidents", open_incidents)

    left, right = st.columns(2)

    with left:
        st.subheader("Recent Reports")

        if total:
            st.dataframe(
                df[
                    [
                        "id",
                        "created_at",
                        "category",
                        "severity",
                        "status"
                    ]
                ].head(8),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No reports available.")

    with right:
        st.subheader("Reports by Category")

        if total:
            counts = (
                df["category"]
                .value_counts()
                .rename_axis("Category")
                .reset_index(name="Reports")
            )

            chart = px.pie(
                counts,
                names="Category",
                values="Reports",
                hole=0.5
            )

            st.plotly_chart(
                chart,
                use_container_width=True
            )

    st.subheader("Environmental Intelligence Cards")

    if total:
        top_reports = analysed.sort_values(
            "priority", ascending=False
        ).head(5)

        for _, report in top_reports.iterrows():

            with st.container(border=True):

                st.markdown(
                    f"### Incident #{report['id']} "
                    f"· {report['category']}"
                )

                a, b, c = st.columns(3)

                a.metric(
                    "Priority Score",
                    f"{report['priority']}/100"
                )

                b.metric(
                    "Related Reports",
                    int(report["related_count"])
                )

                c.metric(
                    "Confidence Indicator",
                    f"{report['confidence']}/100"
                )

                st.write(
                    f"**Signal:** {report['hotspot']}"
                )

                st.write(
                    f"**Evidence:** "
                    f"{report['verification_status']}"
                )

                st.write(
                    f"**Status:** {report['status']}"
                )

    st.caption(
        "Scores are prototype indicators, not verified "
        "environmental measurements."
    )


# ---------------- SUBMIT REPORT ----------------

elif page == "Submit Report":

    st.subheader("Submit Environmental Report")

    with st.form("report_form", clear_on_submit=True):

        col1, col2 = st.columns(2)

        with col1:

            category = st.selectbox(
                "Environmental Issue",
                [
                    "Water pollution",
                    "Illegal dumping",
                    "Deforestation",
                    "Air pollution",
                    "Wildlife concern",
                    "Other"
                ]
            )

            severity = st.selectbox(
                "Severity",
                ["Low", "Medium", "High", "Critical"]
            )

            latitude = st.number_input(
                "Latitude",
                value=17.3850,
                format="%.6f"
            )

        with col2:

            longitude = st.number_input(
                "Longitude",
                value=78.4867,
                format="%.6f"
            )

            photo = st.file_uploader(
                "Upload Evidence Photo",
                type=["jpg", "jpeg", "png"]
            )

        description = st.text_area(
            "Describe the environmental issue"
        )

        submit = st.form_submit_button(
            "Submit Report",
            type="primary",
            use_container_width=True
        )

        if submit:

            if not description.strip():
                st.error("Please enter a description.")

            elif not (
                -90 <= latitude <= 90 and
                -180 <= longitude <= 180
            ):
                st.error("Enter valid coordinates.")

            else:

                result = database.add_report(
                    category,
                    severity,
                    description,
                    latitude,
                    longitude,
                    photo.getvalue() if photo else None,
                    photo.name if photo else None
                )

                st.success(
                    f"Report #{result['report_id']} submitted!"
                )

                if result["duplicate_of"]:
                    st.warning(
                        "Exact duplicate image detected. "
                        f"It matches report #{result['duplicate_of']}."
                    )

                st.rerun()


# ---------------- ENVIRONMENTAL MAP ----------------

elif page == "Environmental Map":

    st.subheader("Environmental Monitoring Map")

    layer = st.radio(
        "Select Map Layer",
        [
            "Reports and Hotspots",
            "Silent Zone Detection"
        ],
        horizontal=True
    )

    if df.empty:

        st.info("No reports available.")

    else:

        center = [
            float(df["latitude"].mean()),
            float(df["longitude"].mean())
        ]

        m = folium.Map(
            location=center,
            zoom_start=11
        )

        if layer == "Reports and Hotspots":

            colors = {
                "Low": "green",
                "Medium": "blue",
                "High": "orange",
                "Critical": "red"
            }

            for _, report in analysed.iterrows():

                folium.CircleMarker(
                    location=[
                        report["latitude"],
                        report["longitude"]
                    ],
                    radius=8,
                    color=colors.get(
                        report["severity"], "gray"
                    ),
                    fill=True,
                    fill_opacity=0.8,
                    popup=(
                        f"Report #{report['id']}<br>"
                        f"{report['category']}<br>"
                        f"{report['hotspot']}<br>"
                        f"Priority: {report['priority']}/100"
                    )
                ).add_to(m)

        else:

            min_lat = float(df["latitude"].min() - 0.05)
            max_lat = float(df["latitude"].max() + 0.05)
            min_lon = float(df["longitude"].min() - 0.05)
            max_lon = float(df["longitude"].max() + 0.05)

            gaps = intelligence.detect_silent_zones(
                reports,
                bounds=(
                    min_lat,
                    max_lat,
                    min_lon,
                    max_lon
                )
            )

            for cell in gaps:

                folium.Rectangle(
                    bounds=[
                        [cell["south"], cell["west"]],
                        [cell["north"], cell["east"]]
                    ],
                    color="orange",
                    fill=True,
                    fill_opacity=0.2,
                    popup=(
                        f"Monitoring gap: "
                        f"{cell['report_count']} reports"
                    )
                ).add_to(m)

            st.warning(
                "Highlighted areas have low reporting activity. "
                "This does not mean they are environmentally clean "
                "or polluted."
            )

        st_folium(
            m,
            use_container_width=True,
            height=520
        )


# ---------------- INCIDENT TRACKER ----------------

elif page == "Incident Tracker":

    st.subheader("Incident Lifecycle Tracker")

    if df.empty:

        st.info("No reports available.")

    else:

        st.dataframe(
            df[
                [
                    "id",
                    "created_at",
                    "category",
                    "severity",
                    "verification_status",
                    "status"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        report_id = st.selectbox(
            "Select Report ID",
            df["id"].astype(int).tolist()
        )

        selected = df[
            df["id"] == report_id
        ].iloc[0]

        col1, col2 = st.columns(2)

        with col1:

            new_status = st.selectbox(
                "Incident Status",
                database.STATUSES,
                index=database.STATUSES.index(
                    selected["status"]
                )
            )

            if st.button("Update Incident Status"):

                database.update_status(
                    report_id,
                    new_status
                )

                st.success("Incident status updated.")
                st.rerun()

        with col2:

            new_verification = st.selectbox(
                "Evidence Review",
                database.VERIFICATION_STATUSES,
                index=database.VERIFICATION_STATUSES.index(
                    selected["verification_status"]
                )
            )

            if st.button("Update Evidence Review"):

                database.update_verification(
                    report_id,
                    new_verification
                )

                st.success("Evidence status updated.")
                st.rerun()


st.divider()

st.caption(
    "EcoPulse Sentinel | Environmental Intelligence Prototype"
)
