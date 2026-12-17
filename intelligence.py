
import math
from datetime import datetime, timezone

import pandas as pd


# ------------------------------------------
# CONFIGURATION
# ------------------------------------------

SEVERITY_SCORES = {
    "Low": 20,
    "Medium": 45,
    "High": 75,
    "Critical": 100
}


# ------------------------------------------
# DISTANCE CALCULATION
# ------------------------------------------

def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates in kilometres."""

    earth_radius = 6371

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * earth_radius * math.asin(
        min(1, math.sqrt(a))
    )


# ------------------------------------------
# HOTSPOT DETECTION
# ------------------------------------------

def simple_dbscan(points, eps_km=0.8, min_samples=2):
    """
    Lightweight DBSCAN-style clustering.
    No external machine-learning library required.
    """

    labels = [-1] * len(points)
    visited = set()
    cluster_id = 0

    def neighbours(index):
        result = []

        for j, point in enumerate(points):
            if calculate_distance(
                points[index][0],
                points[index][1],
                point[0],
                point[1]
            ) <= eps_km:
                result.append(j)

        return result

    for i in range(len(points)):

        if i in visited:
            continue

        visited.add(i)
        nearby = neighbours(i)

        if len(nearby) < min_samples:
            continue

        labels[i] = cluster_id
        queue = list(nearby)
        queued = set(queue)

        while queue:

            j = queue.pop(0)

            if j not in visited:
                visited.add(j)
                new_neighbours = neighbours(j)

                if len(new_neighbours) >= min_samples:
                    for neighbour in new_neighbours:
                        if neighbour not in queued:
                            queue.append(neighbour)
                            queued.add(neighbour)

            if labels[j] == -1:
                labels[j] = cluster_id

        cluster_id += 1

    return labels


def detect_hotspots(reports):
    """Identify groups of geographically close reports."""

    df = pd.DataFrame(reports)

    if df.empty:
        return pd.DataFrame()

    df = df.dropna(subset=["latitude", "longitude"]).copy()

    if df.empty:
        return pd.DataFrame()

    points = list(zip(
        df["latitude"].astype(float),
        df["longitude"].astype(float)
    ))

    df["cluster"] = simple_dbscan(
        points,
        eps_km=0.8,
        min_samples=2
    )

    df["hotspot"] = df["cluster"] != -1

    return df


# ------------------------------------------
# PRIORITY SCORE
# ------------------------------------------

def calculate_priority_score(
    severity_score,
    frequency_score,
    recency_score
):
    """Calculate a heuristic environmental incident priority."""

    score = (
        0.40 * severity_score
        + 0.30 * frequency_score
        + 0.30 * recency_score
    )

    return round(min(100, max(0, score)), 2)


# ------------------------------------------
# CONFIDENCE SCORE
# ------------------------------------------

def calculate_confidence(related_count):
    """Estimate corroboration based on related reports."""

    return min(100, max(0, related_count * 20))


# ------------------------------------------
# COMPLETE REPORT ANALYSIS
# ------------------------------------------

def analyse(reports):
    """
    Analyse reports and calculate:
    - Geographic clusters
    - Related report counts
    - Hotspot indicators
    - Priority scores
    - Confidence indicators
    """

    df = pd.DataFrame(reports)

    if df.empty:
        return df

    required_columns = [
        "latitude",
        "longitude",
        "severity",
        "created_at"
    ]

    for column in required_columns:
        if column not in df.columns:
            raise ValueError(
                f"Missing required report column: {column}"
            )

    df = df.copy()

    df["latitude"] = pd.to_numeric(
        df["latitude"], errors="coerce"
    )
    df["longitude"] = pd.to_numeric(
        df["longitude"], errors="coerce"
    )

    valid = df["latitude"].notna() & df["longitude"].notna()

    df["cluster"] = -1

    if valid.any():
        points = list(zip(
            df.loc[valid, "latitude"],
            df.loc[valid, "longitude"]
        ))

        df.loc[valid, "cluster"] = simple_dbscan(
            points,
            eps_km=0.8,
            min_samples=2
        )

    df["cluster"] = df["cluster"].astype(int)

    cluster_counts = df[df["cluster"] != -1][
        "cluster"
    ].value_counts()

    df["related_count"] = df["cluster"].map(
        cluster_counts
    ).fillna(1).astype(int)

    df["hotspot"] = df["cluster"] != -1

    # Severity score
    df["severity_score"] = (
        df["severity"]
        .map(SEVERITY_SCORES)
        .fillna(20)
    )

    # Frequency score
    max_frequency = max(
        1,
        int(df["related_count"].max())
    )

    df["frequency_score"] = (
        df["related_count"] / max_frequency
    ) * 100

    # Recency score
    now = datetime.now(timezone.utc)

    def get_recency_score(created_at):
        try:
            report_date = datetime.fromisoformat(
                str(created_at).replace("Z", "+00:00")
            )

            if report_date.tzinfo is None:
                report_date = report_date.replace(
                    tzinfo=timezone.utc
                )

            age_days = max(
                0,
                (now - report_date).total_seconds() / 86400
            )

            return max(
                0,
                100 * math.exp(-age_days / 30)
            )

        except (ValueError, TypeError):
            return 50

    df["recency_score"] = df["created_at"].apply(
        get_recency_score
    )

    # Final priority score
    df["priority"] = df.apply(
        lambda row: calculate_priority_score(
            row["severity_score"],
            row["frequency_score"],
            row["recency_score"]
        ),
        axis=1
    )

    # Confidence / corroboration indicator
    df["confidence"] = df["related_count"].apply(
        calculate_confidence
    )

    return df


# ------------------------------------------
# SILENT ZONE DETECTION
# ------------------------------------------

def detect_silent_zones(
    reports,
    bounds=(17.30, 17.50, 78.30, 78.60),
    grid_size=0.02
):
    """
    Identify grid cells with low reporting activity.

    Returns cells containing zero or one report.
    These indicate monitoring gaps, NOT proof that
    an area is environmentally clean or polluted.
    """

    min_lat, max_lat, min_lon, max_lon = bounds

    df = pd.DataFrame(reports)

    if not df.empty:
        df["latitude"] = pd.to_numeric(
            df["latitude"], errors="coerce"
        )
        df["longitude"] = pd.to_numeric(
            df["longitude"], errors="coerce"
        )

        df = df.dropna(
            subset=["latitude", "longitude"]
        )

    cells = []

    lat = min_lat

    while lat < max_lat:

        lon = min_lon

        while lon < max_lon:

            north = min(lat + grid_size, max_lat)
            east = min(lon + grid_size, max_lon)

            count = 0

            if not df.empty:
                count = int(
                    (
                        (df["latitude"] >= lat)
                        & (df["latitude"] < north)
                        & (df["longitude"] >= lon)
                        & (df["longitude"] < east)
                    ).sum()
                )

            if count <= 1:
                cells.append({
                    "south": lat,
                    "north": north,
                    "west": lon,
                    "east": east,
                    "report_count": count
                })

            lon += grid_size

        lat += grid_size

    return pd.DataFrame(cells)
