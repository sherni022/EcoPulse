
import pandas as pd
from sklearn.cluster import DBSCAN
from datetime import datetime


SEVERITY_POINTS = {
    "Low": 20,
    "Medium": 45,
    "High": 75,
    "Critical": 100
}


def analyse(reports):
    df = pd.DataFrame(reports).copy()

    if df.empty:
        return df

    df["latitude"] = pd.to_numeric(df["latitude"])
    df["longitude"] = pd.to_numeric(df["longitude"])

    coordinates = df[["latitude", "longitude"]].values

    # Group reports within an approximate 800-metre radius.
    df["cluster"] = DBSCAN(
        eps=0.8 / 111,
        min_samples=2
    ).fit_predict(coordinates)

    counts = (
        df[df["cluster"] >= 0]
        .groupby("cluster")["id"]
        .transform("count")
    )

    df["related_count"] = counts.fillna(1).astype(int)

    df["hotspot"] = df["cluster"].apply(
        lambda x: f"Potential hotspot {x + 1}"
        if x >= 0 else "Isolated report"
    )

    df["severity_score"] = (
        df["severity"].map(SEVERITY_POINTS).fillna(20)
    )

    df["frequency_score"] = (
        df["related_count"] /
        max(1, int(df["related_count"].max())) * 100
    )

    def recency_score(date_value):
        try:
            date = datetime.fromisoformat(str(date_value))
            days = max(
                0,
                (datetime.now() - date.replace(tzinfo=None)).days
            )
            return max(0, 100 - days * 12)
        except Exception:
            return 30

    df["recency_score"] = df["created_at"].apply(
        recency_score
    )

    df["priority"] = (
        0.40 * df["severity_score"] +
        0.30 * df["frequency_score"] +
        0.30 * df["recency_score"]
    ).round().clip(0, 100).astype(int)

    df["confidence"] = (
        df["related_count"] * 20
    ).clip(upper=100).astype(int)

    return df


def detect_silent_zones(
    reports,
    bounds=(17.30, 17.50, 78.30, 78.60),
    grid_size=0.02
):
    df = pd.DataFrame(reports)
    cells = []

    min_lat, max_lat, min_lon, max_lon = bounds

    lat = min_lat

    while lat < max_lat:
        lon = min_lon

        while lon < max_lon:
            if df.empty:
                count = 0
            else:
                count = int((
                    (df["latitude"] >= lat) &
                    (df["latitude"] < lat + grid_size) &
                    (df["longitude"] >= lon) &
                    (df["longitude"] < lon + grid_size)
                ).sum())

            if count <= 1:
                cells.append({
                    "south": lat,
                    "north": min(lat + grid_size, max_lat),
                    "west": lon,
                    "east": min(lon + grid_size, max_lon),
                    "report_count": count,
                    "label": "Potential monitoring gap"
                })

            lon += grid_size

        lat += grid_size

    return cells
