"""Shared fixed datasets for Arc 2 ("The Language of Data") components.

Not a registered visualization itself (leading underscore, not listed in
visualization_registry) - just the one place the small DashDrop delivery
sample and the "fresh dataset" used by ML-034 live, so every Arc 2
component that needs them (ml_data_table, ml_chart_explorer,
ml_dataframe_lab, ...) reads the exact same data instead of each
hand-duplicating a near-identical table that could quietly drift apart.
"""

from __future__ import annotations

import pandas as pd

# --- DashDrop deliveries -----------------------------------------------
# A small, realistic sample (not the full "842 deliveries" DashDrop
# actually has - see ML-021, which deliberately shows a small sample
# before revealing the full dataset's size as a separate stated number).
# Deliberately right-skewed (most times 29-60, one at 71) and with real
# variety across weather/traffic/vehicle for bar/histogram/scatter use.

DELIVERIES_ROWS: list[dict] = [
    {"delivery_id": "D1001", "distance_km": 4.2, "weather": "Rain", "traffic": "Medium", "vehicle_type": "Bike", "order_value": 18.50, "delivery_time": 41},
    {"delivery_id": "D1002", "distance_km": 7.8, "weather": "Sunny", "traffic": "Low", "vehicle_type": "Car", "order_value": 32.00, "delivery_time": 54},
    {"delivery_id": "D1003", "distance_km": 2.1, "weather": "Rain", "traffic": "Low", "vehicle_type": "Bike", "order_value": 12.00, "delivery_time": 32},
    {"delivery_id": "D1004", "distance_km": 5.5, "weather": "Sunny", "traffic": "High", "vehicle_type": "Car", "order_value": 24.75, "delivery_time": 47},
    {"delivery_id": "D1005", "distance_km": 3.0, "weather": "Cloudy", "traffic": "Medium", "vehicle_type": "Bike", "order_value": 15.20, "delivery_time": 35},
    {"delivery_id": "D1006", "distance_km": 9.1, "weather": "Sunny", "traffic": "Medium", "vehicle_type": "Car", "order_value": 41.00, "delivery_time": 58},
    {"delivery_id": "D1007", "distance_km": 1.8, "weather": "Rain", "traffic": "Low", "vehicle_type": "Bike", "order_value": 9.99, "delivery_time": 30},
    {"delivery_id": "D1008", "distance_km": 6.4, "weather": "Cloudy", "traffic": "High", "vehicle_type": "Car", "order_value": 28.30, "delivery_time": 52},
    {"delivery_id": "D1009", "distance_km": 4.9, "weather": "Sunny", "traffic": "Low", "vehicle_type": "Bike", "order_value": 19.00, "delivery_time": 38},
    {"delivery_id": "D1010", "distance_km": 8.6, "weather": "Rain", "traffic": "High", "vehicle_type": "Car", "order_value": 35.60, "delivery_time": 63},
    {"delivery_id": "D1011", "distance_km": 2.7, "weather": "Sunny", "traffic": "Low", "vehicle_type": "Bike", "order_value": 13.40, "delivery_time": 31},
    {"delivery_id": "D1012", "distance_km": 5.0, "weather": "Cloudy", "traffic": "Medium", "vehicle_type": "Car", "order_value": 22.00, "delivery_time": 45},
    {"delivery_id": "D1013", "distance_km": 3.5, "weather": "Rain", "traffic": "Medium", "vehicle_type": "Bike", "order_value": 16.75, "delivery_time": 39},
    {"delivery_id": "D1014", "distance_km": 7.2, "weather": "Sunny", "traffic": "High", "vehicle_type": "Car", "order_value": 30.10, "delivery_time": 55},
    {"delivery_id": "D1015", "distance_km": 4.0, "weather": "Cloudy", "traffic": "Low", "vehicle_type": "Bike", "order_value": 17.50, "delivery_time": 36},
    {"delivery_id": "D1016", "distance_km": 6.8, "weather": "Rain", "traffic": "High", "vehicle_type": "Car", "order_value": 27.00, "delivery_time": 60},
    {"delivery_id": "D1017", "delivery_time": 29, "distance_km": 2.4, "weather": "Sunny", "traffic": "Low", "vehicle_type": "Bike", "order_value": 11.30},
    {"delivery_id": "D1018", "distance_km": 5.9, "weather": "Cloudy", "traffic": "Medium", "vehicle_type": "Car", "order_value": 25.40, "delivery_time": 48},
    {"delivery_id": "D1019", "distance_km": 9.5, "weather": "Rain", "traffic": "High", "vehicle_type": "Car", "order_value": 38.90, "delivery_time": 71},
    {"delivery_id": "D1020", "distance_km": 3.8, "weather": "Sunny", "traffic": "Medium", "vehicle_type": "Bike", "order_value": 18.00, "delivery_time": 37},
]

DELIVERIES_FULL_DATASET_SIZE = 842
DELIVERIES_COLUMNS = ["delivery_id", "distance_km", "weather", "traffic", "vehicle_type", "order_value", "delivery_time"]


def deliveries_df() -> pd.DataFrame:
    return pd.DataFrame(DELIVERIES_ROWS)[DELIVERIES_COLUMNS]


# --- A fresh, unfamiliar dataset for ML-034 -----------------------------
# Deliberately a different domain (student study behavior) so the
# learner has to generalize the investigation method rather than
# recognize the same DashDrop columns again. Includes: an identifier
# (student_id), a no-obvious-target flavor if grouped, a right-skew-ish
# numeric field (forum_posts), and one clear unusual observation.

STUDENT_ROWS: list[dict] = [
    {"student_id": "S001", "study_hours": 6.5, "practice_quizzes": 12, "forum_posts": 2, "attendance_pct": 92, "final_score": 78},
    {"student_id": "S002", "study_hours": 3.0, "practice_quizzes": 5, "forum_posts": 0, "attendance_pct": 70, "final_score": 58},
    {"student_id": "S003", "study_hours": 8.0, "practice_quizzes": 15, "forum_posts": 4, "attendance_pct": 95, "final_score": 88},
    {"student_id": "S004", "study_hours": 5.5, "practice_quizzes": 10, "forum_posts": 1, "attendance_pct": 85, "final_score": 74},
    {"student_id": "S005", "study_hours": 2.5, "practice_quizzes": 4, "forum_posts": 0, "attendance_pct": 60, "final_score": 51},
    {"student_id": "S006", "study_hours": 7.0, "practice_quizzes": 13, "forum_posts": 3, "attendance_pct": 90, "final_score": 82},
    {"student_id": "S007", "study_hours": 4.0, "practice_quizzes": 8, "forum_posts": 1, "attendance_pct": 78, "final_score": 66},
    {"student_id": "S008", "study_hours": 9.5, "practice_quizzes": 18, "forum_posts": 22, "attendance_pct": 97, "final_score": 91},
    {"student_id": "S009", "study_hours": 3.5, "practice_quizzes": 6, "forum_posts": 0, "attendance_pct": 72, "final_score": 60},
    {"student_id": "S010", "study_hours": 6.0, "practice_quizzes": 11, "forum_posts": 2, "attendance_pct": 88, "final_score": 76},
    {"student_id": "S011", "study_hours": 5.0, "practice_quizzes": 9, "forum_posts": 1, "attendance_pct": 82, "final_score": 71},
    {"student_id": "S012", "study_hours": 1.0, "practice_quizzes": 2, "forum_posts": 0, "attendance_pct": 45, "final_score": 39},
    {"student_id": "S013", "study_hours": 7.5, "practice_quizzes": 14, "forum_posts": 3, "attendance_pct": 93, "final_score": 85},
    {"student_id": "S014", "study_hours": 4.5, "practice_quizzes": 7, "forum_posts": 1, "attendance_pct": 80, "final_score": 68},
    {"student_id": "S015", "study_hours": 6.8, "practice_quizzes": 12, "forum_posts": 2, "attendance_pct": 89, "final_score": 79},
    {"student_id": "S016", "study_hours": 8.5, "practice_quizzes": 16, "forum_posts": 5, "attendance_pct": 96, "final_score": 90},
    {"student_id": "S017", "study_hours": 3.2, "practice_quizzes": 5, "forum_posts": 0, "attendance_pct": 68, "final_score": 55},
    {"student_id": "S018", "study_hours": 5.8, "practice_quizzes": 10, "forum_posts": 2, "attendance_pct": 86, "final_score": 75},
]

STUDENT_COLUMNS = ["student_id", "study_hours", "practice_quizzes", "forum_posts", "attendance_pct", "final_score"]


def student_df() -> pd.DataFrame:
    return pd.DataFrame(STUDENT_ROWS)[STUDENT_COLUMNS]
