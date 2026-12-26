
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="Healthcare Supply Chain AI",
    page_icon="🏥",
    layout="wide"
)

st.title("🏥 Healthcare Supply Chain AI")
st.caption("Smart Medicine Distribution & Shortage Management")

# Sample datasets
sample_demand = pd.DataFrame({
    "hospital_id": ["H01", "H02", "H03", "H01", "H02", "H03"],
    "hospital_name": [
        "City General Hospital",
        "Care Hospital",
        "District Hospital",
        "City General Hospital",
        "Care Hospital",
        "District Hospital"
    ],
    "medicine_id": ["M01", "M01", "M01", "M02", "M02", "M02"],
    "medicine_name": [
        "Paracetamol", "Paracetamol", "Paracetamol",
        "Amoxicillin", "Amoxicillin", "Amoxicillin"
    ],
    "required_quantity": [100, 80, 70, 60, 50, 40]
})

sample_inventory = pd.DataFrame({
    "medicine_id": ["M01", "M02"],
    "medicine_name": ["Paracetamol", "Amoxicillin"],
    "available_stock": [200, 180]
})

# Sidebar
st.sidebar.header("Dashboard Settings")

mode = st.sidebar.radio(
    "Select dataset",
    ["Sample Dataset", "Upload Dataset"]
)

if mode == "Sample Dataset":
    demand = sample_demand.copy()
    inventory = sample_inventory.copy()

else:
    st.sidebar.subheader("Upload CSV Files")

    demand_file = st.sidebar.file_uploader(
        "Hospital Demand CSV",
        type=["csv"]
    )

    inventory_file = st.sidebar.file_uploader(
        "Medicine Inventory CSV",
        type=["csv"]
    )

    if demand_file is None or inventory_file is None:
        st.info("Upload both CSV files to generate the dashboard.")
        st.stop()

    try:
        demand = pd.read_csv(
            demand_file,
            dtype={"hospital_id": str, "medicine_id": str}
        )

        inventory = pd.read_csv(
            inventory_file,
            dtype={"medicine_id": str}
        )

    except Exception as e:
        st.error(f"Unable to read CSV: {e}")
        st.stop()

# Validate dataset columns
demand_cols = [
    "hospital_id",
    "medicine_id",
    "required_quantity",
    "hospital_name",
    "medicine_name"
]

inventory_cols = [
    "medicine_id",
    "available_stock",
    "medicine_name"
]

if not set(demand_cols).issubset(demand.columns):
    st.error(f"Demand CSV must contain: {demand_cols}")
    st.stop()

if not set(inventory_cols).issubset(inventory.columns):
    st.error(f"Inventory CSV must contain: {inventory_cols}")
    st.stop()

demand = demand[demand_cols].copy()
inventory = inventory[inventory_cols].copy()

if demand.empty or inventory.empty:
    st.error("Dataset is empty.")
    st.stop()

if demand.isna().any().any() or inventory.isna().any().any():
    st.error("Dataset contains missing values.")
    st.stop()

# Clean IDs and names
for df, cols in [
    (demand, ["hospital_id", "medicine_id",
              "hospital_name", "medicine_name"]),
    (inventory, ["medicine_id", "medicine_name"])
]:
    for col in cols:
        df[col] = df[col].astype(str).str.strip()

        if df[col].eq("").any():
            st.error("IDs and names cannot be blank.")
            st.stop()

# Validate quantities
demand["required_quantity"] = pd.to_numeric(
    demand["required_quantity"], errors="coerce"
)

inventory["available_stock"] = pd.to_numeric(
    inventory["available_stock"], errors="coerce"
)

for df, col in [
    (demand, "required_quantity"),
    (inventory, "available_stock")
]:
    if (
        df[col].isna().any()
        or (df[col] < 0).any()
        or (df[col] % 1 != 0).any()
    ):
        st.error("Quantities must be non-negative whole numbers.")
        st.stop()

if inventory["medicine_id"].duplicated().any():
    st.error("Inventory must have one row per medicine_id.")
    st.stop()

missing = (
    set(demand["medicine_id"])
    - set(inventory["medicine_id"])
)

if missing:
    st.error(f"Missing inventory for medicines: {sorted(missing)}")
    st.stop()

# Create name mappings
hospital_names = demand.set_index(
    "hospital_id"
)["hospital_name"].to_dict()

medicine_names = inventory.set_index(
    "medicine_id"
)["medicine_name"].to_dict()

# Combine repeated requests
demand = demand.groupby(
    ["hospital_id", "medicine_id"],
    sort=False,
    as_index=False
)["required_quantity"].sum()


# Hospital Priority Settings
st.sidebar.subheader("Hospital Priority")

priority_map = {}

for hospital_id, hospital_name in hospital_names.items():
    priority = st.sidebar.selectbox(
        hospital_name,
        ["High", "Medium", "Low"],
        index=1,
        key=f"priority_{hospital_id}"
    )
    priority_map[hospital_id] = priority

priority_rank = {"High": 1, "Medium": 2, "Low": 3}

demand["priority"] = demand["hospital_id"].map(priority_map)
demand["priority_rank"] = demand["priority"].map(priority_rank)

demand = demand.sort_values("priority_rank", kind="stable")

# Allocation algorithm
stock = inventory.set_index(
    "medicine_id"
)["available_stock"].to_dict()

remaining = stock.copy()
rows = []

for row in demand.itertuples(index=False):

    medicine = row.medicine_id
    required = int(row.required_quantity)

    allocated = min(required, int(remaining[medicine]))
    shortage = required - allocated

    remaining[medicine] -= allocated

    rows.append({
        "hospital_id": row.hospital_id,
        "medicine_id": medicine,
        "required_quantity": required,
        "allocated_quantity": allocated,
        "shortage": shortage
    })

allocation = pd.DataFrame(rows)

# Add hospital and medicine names
allocation["hospital_name"] = allocation[
    "hospital_id"
].map(hospital_names)

allocation["medicine_name"] = allocation[
    "medicine_id"
].map(medicine_names)

# Display columns without IDs
display_cols = [
    "hospital_name",
    "medicine_name",
    "required_quantity",
    "allocated_quantity",
    "shortage"
]

allocation_display = allocation[display_cols].copy()


# AP HOSPITAL DIRECTORY & REPORTED MEDICINE EVIDENCE
st.divider()
st.header("🏥 Andhra Pradesh Hospital Directory & Medicine Reports")
st.caption(
    "Hospital directory and publicly reported medicine-shortage evidence. "
    "Regional reports are not confirmed stock records for individual hospitals."
)

@st.cache_data
def load_project_csv(path):
    return pd.read_csv(path)

hospital_file = "datasets/master_ap_hospitals_28_districts.csv"
evidence_file = "datasets/medicine_evidence_clean.csv"

try:
    ap_hospitals = load_project_csv(hospital_file)
    medicine_evidence = load_project_csv(evidence_file)
except FileNotFoundError as e:
    st.error(
        f"Required project dataset not found: {e}. "
        "Keep master_ap_hospitals_28_districts.csv and medicine_evidence_clean.csv "
        "inside the datasets folder next to app.py."
    )
    st.stop()
except Exception as e:
    st.error(f"Unable to load hospital/medicine datasets: {e}")
    st.stop()

required_hospital_cols = ["Hospital_Name", "District", "Hospital_Type", "Verification_Status"]
required_evidence_cols = [
    "Medicine_Name", "Stock_Status", "Evidence_Level", "Source",
    "Report_Date", "Dashboard_Evidence_Category", "Hospital_or_Group"
]

if not set(required_hospital_cols).issubset(ap_hospitals.columns):
    st.error(f"Hospital dataset must contain these columns: {required_hospital_cols}")
    st.stop()
if not set(required_evidence_cols).issubset(medicine_evidence.columns):
    st.error(f"Medicine evidence dataset must contain these columns: {required_evidence_cols}")
    st.stop()

h1, h2, h3 = st.columns(3)
h1.metric("Hospital records", len(ap_hospitals))
h2.metric("Reported medicine records", len(medicine_evidence))
h3.metric("Unique reported medicines", medicine_evidence["Medicine_Name"].nunique())

hospital_tab, medicine_tab = st.tabs(["Hospital Directory", "Medicine Shortage Reports"])

with hospital_tab:
    st.subheader("Search Andhra Pradesh Government Hospitals")
    district_options = ["All districts"] + sorted(ap_hospitals["District"].dropna().astype(str).unique().tolist())
    selected_district = st.selectbox("Filter by district", district_options, key="ap_hospital_district")
    hospital_options_df = ap_hospitals.copy()
    if selected_district != "All districts":
        hospital_options_df = hospital_options_df[
            hospital_options_df["District"].astype(str) == selected_district
        ]
    hospital_options = sorted(hospital_options_df["Hospital_Name"].dropna().astype(str).unique().tolist())
    selected_hospital = st.selectbox("Select hospital", hospital_options, key="ap_hospital_name")

    if selected_hospital:
        selected_rows = ap_hospitals[
            ap_hospitals["Hospital_Name"].astype(str) == selected_hospital
        ]
        selected_row = selected_rows.iloc[0]
        d1, d2, d3 = st.columns(3)
        d1.metric("District", str(selected_row["District"]))
        d2.metric("Hospital type", str(selected_row["Hospital_Type"]))
        d3.metric("Hospital-specific stock", "Unavailable")
        st.caption(f"Directory verification: {selected_row['Verification_Status']}")
        st.warning(
            "No verified facility-specific medicine stock record is currently available "
            "for this hospital in the collected dataset. Regional reports below must not "
            "be interpreted as confirmed shortages at this hospital."
        )

    st.subheader("Hospital directory")
    st.dataframe(
        hospital_options_df[["Hospital_Name", "District", "Hospital_Type", "Ownership", "Verification_Status"]],
        hide_index=True,
        use_container_width=True
    )
    st.download_button(
        "Download hospital directory CSV",
        data=ap_hospitals.to_csv(index=False).encode("utf-8"),
        file_name="master_ap_hospitals_28_districts.csv",
        mime="text/csv",
        key="download_ap_hospitals"
    )

with medicine_tab:
    st.subheader("Reported medicine-shortage evidence")
    st.info(
        "These are 97 evidence records from regional, statewide and media reports. "
        "They do not provide verified available-stock, minimum-stock or shortage quantities "
        "for the 223 individual hospitals."
    )
    medicine_search = st.text_input("Search medicine name", key="ap_medicine_search").strip()
    category_options = ["All categories"] + sorted(
        medicine_evidence["Dashboard_Evidence_Category"].dropna().astype(str).unique().tolist()
    )
    selected_category = st.selectbox(
        "Filter evidence category", category_options, key="ap_evidence_category"
    )
    filtered_evidence = medicine_evidence.copy()
    if medicine_search:
        filtered_evidence = filtered_evidence[
            filtered_evidence["Medicine_Name"].astype(str).str.contains(
                medicine_search, case=False, na=False
            )
        ]
    if selected_category != "All categories":
        filtered_evidence = filtered_evidence[
            filtered_evidence["Dashboard_Evidence_Category"].astype(str) == selected_category
        ]

    evidence_display_cols = [
        "Medicine_Name", "Stock_Status", "Dashboard_Evidence_Category",
        "Hospital_or_Group", "District", "Source", "Report_Date"
    ]
    available_display_cols = [c for c in evidence_display_cols if c in filtered_evidence.columns]
    st.dataframe(
        filtered_evidence[available_display_cols],
        hide_index=True,
        use_container_width=True
    )
    st.caption(
        f"Showing {len(filtered_evidence)} of {len(medicine_evidence)} evidence records. "
        "No stock quantities have been inferred or invented."
    )
    st.download_button(
        "Download medicine evidence CSV",
        data=medicine_evidence.to_csv(index=False).encode("utf-8"),
        file_name="medicine_evidence_clean.csv",
        mime="text/csv",
        key="download_medicine_evidence"
    )


# Hospital View
import os

view = st.radio(
    "Select Dashboard View",
    ["Admin Dashboard", "Hospital View"],
    horizontal=True
)

if view == "Hospital View":

    st.subheader("Hospital Medicine Status")

    hospital_file = "datasets/master_ap_hospitals_28_districts.csv"
    medicine_file = "datasets/medicine_evidence_clean.csv"

    if not os.path.exists(hospital_file):
        st.error("Hospital directory file not found.")
        st.stop()

    hospitals_df = pd.read_csv(hospital_file)

    hospital_names_list = sorted(
        hospitals_df["Hospital_Name"].dropna().unique().tolist()
    )

    selected_hospital = st.selectbox(
        "Search and Select Hospital",
        options=hospital_names_list,
        index=None,
        placeholder="Type hospital name..."
    )

    if selected_hospital:

        selected_data = hospitals_df[
            hospitals_df["Hospital_Name"] == selected_hospital
        ]

        hospital = selected_data.iloc[0]

        st.success(f"Selected Hospital: {selected_hospital}")

        c1, c2, c3 = st.columns(3)
        c1.metric("District", hospital["District"])
        c2.metric("Hospital Type", hospital["Hospital_Type"])
        c3.metric("Stock Status", "Unavailable")

        st.info(
            "Verified hospital-specific medicine stock data "
            "is currently unavailable."
        )

        st.subheader("Most Reported Medicine Shortages")

        if os.path.exists(medicine_file):

            medicine_df = pd.read_csv(medicine_file)

            top_medicines = (
                medicine_df["Medicine_Name"]
                .dropna()
                .value_counts()
                .head(10)
                .rename_axis("Medicine Name")
                .reset_index(name="Report Count")
            )

            st.caption(
                "Regional reports only. These are not confirmed "
                "stock-outs at the selected hospital."
            )

            st.dataframe(
                top_medicines,
                use_container_width=True,
                hide_index=True
            )

        else:
            st.warning("Medicine evidence file not found.")

    st.stop()

# Summary metrics
total_required = int(allocation["required_quantity"].sum())
total_allocated = int(allocation["allocated_quantity"].sum())
total_shortage = int(allocation["shortage"].sum())
total_stock = int(inventory["available_stock"].sum())

st.subheader("📊 Dashboard Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Hospitals", demand["hospital_id"].nunique())
c2.metric("Medicines", inventory["medicine_id"].nunique())
c3.metric("Available Stock", total_stock)
c4.metric("Total Shortage", total_shortage)

c5, c6, c7 = st.columns(3)

c5.metric("Total Demand", total_required)
c6.metric("Allocated Quantity", total_allocated)

fulfillment = (
    100 * total_allocated / total_required
    if total_required else 0
)

c7.metric("Demand Fulfilled", f"{fulfillment:.1f}%")

st.divider()

# Dashboard tabs
tab1, tab2, tab3, tab4 = st.tabs([
    "Analytics",
    "Allocation",
    "Stock Alerts",
    "Dataset"
])

# TAB 1: Analytics
with tab1:

    st.subheader("Medicine Demand vs Allocation")

    medicine_summary = allocation.groupby(
        "medicine_name"
    )[[
        "required_quantity",
        "allocated_quantity",
        "shortage"
    ]].sum()

    st.bar_chart(medicine_summary)

    st.subheader("Hospital-wise Shortage")

    hospital_shortage = allocation.groupby(
        "hospital_name"
    )[["shortage"]].sum()

    st.bar_chart(hospital_shortage)

    st.subheader("Available vs Remaining Stock")

    stock_summary = inventory.copy()

    stock_summary["remaining_stock"] = (
        stock_summary["medicine_id"].map(remaining)
    )

    st.bar_chart(
        stock_summary.set_index("medicine_name")[
            ["available_stock", "remaining_stock"]
        ]
    )

# TAB 2: Allocation
with tab2:

    st.subheader("Hospital-wise Medicine Allocation")

    hospital_filter = st.selectbox(
        "Select Hospital",
        ["All"] + sorted(
            allocation["hospital_name"].unique().tolist()
        )
    )

    filtered = allocation_display.copy()

    if hospital_filter != "All":
        filtered = filtered[
            filtered["hospital_name"] == hospital_filter
        ]

    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download Allocation CSV",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="medicine_allocation.csv",
        mime="text/csv"
    )

# TAB 3: Stock Alerts
with tab3:

    st.subheader("Medicine Shortage Alerts")

    shortage_rows = allocation_display[
        allocation_display["shortage"] > 0
    ]

    if shortage_rows.empty:
        st.success("All medicine requirements are fulfilled.")

    else:
        st.warning("Medicine shortage detected.")

        st.dataframe(
            shortage_rows,
            use_container_width=True,
            hide_index=True
        )

    st.subheader("Stock Replenishment Required")

    shortage_summary = allocation.groupby(
        "medicine_name",
        as_index=False
    )["shortage"].sum()

    shortage_summary = shortage_summary[
        shortage_summary["shortage"] > 0
    ]

    st.dataframe(
        shortage_summary,
        use_container_width=True,
        hide_index=True
    )

# TAB 4: Dataset
with tab4:

    st.subheader("Hospital Demand Dataset")

    demand_display = demand.copy()

    demand_display["hospital_name"] = (
        demand_display["hospital_id"].map(hospital_names)
    )

    demand_display["medicine_name"] = (
        demand_display["medicine_id"].map(medicine_names)
    )

    st.dataframe(
        demand_display[[
            "hospital_name",
            "medicine_name",
            "required_quantity"
        ]],
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download Demand Template",
        sample_demand.to_csv(index=False).encode("utf-8"),
        "demand_template.csv",
        "text/csv"
    )

    st.subheader("Medicine Inventory Dataset")

    st.dataframe(
        inventory[["medicine_name", "available_stock"]],
        use_container_width=True,
        hide_index=True
    )

    st.download_button(
        "Download Inventory Template",
        sample_inventory.to_csv(index=False).encode("utf-8"),
        "inventory_template.csv",
        "text/csv"
    )



st.divider()
st.subheader("AI Demand Prediction")
st.caption("Demo forecast using simulated demand history.")

import numpy as np

forecast_rows = []

medicine_demand = allocation.groupby(
    "medicine_name"
)["required_quantity"].sum()

for medicine, current_demand in medicine_demand.items():
    periods = np.arange(1, 6)

    history = np.array([
        0.80, 0.85, 0.90, 0.95, 1.00
    ]) * current_demand

    slope, intercept = np.polyfit(periods, history, 1)
    predicted = max(0, round(slope * 6 + intercept))

    forecast_rows.append({
        "Medicine": medicine,
        "Current Demand": int(current_demand),
        "Predicted Demand": int(predicted)
    })

forecast = pd.DataFrame(forecast_rows)

st.dataframe(forecast, hide_index=True)
st.bar_chart(forecast.set_index("Medicine"))


st.divider()
st.subheader("Smart Stock Recommendations")

recommendations = forecast.merge(
    inventory[["medicine_name", "available_stock"]],
    left_on="Medicine",
    right_on="medicine_name",
    how="left"
)

recommendations["Recommended Order"] = (
    recommendations["Predicted Demand"]
    - recommendations["available_stock"]
).clip(lower=0).astype(int)

recommendations["Stock Status"] = recommendations[
    "Recommended Order"
].apply(lambda x: "Reorder Needed" if x > 0 else "Sufficient")

st.dataframe(
    recommendations[[
        "Medicine",
        "available_stock",
        "Predicted Demand",
        "Recommended Order",
        "Stock Status"
    ]],
    hide_index=True
)
