import streamlit as st
import math
import pandas as pd

# Page Configuration
st.set_page_config(page_title="Solar Engineering Matrix Suite", layout="wide")
st.title("☀️ PV Module Connection Sizing Matrix")
st.write("Professional multi-mppt mapping tool using Bottom-Up Symmetrical Even-Sizing, Smart String Dropping, and Strict DC/AC Ratio Guards.")

st.divider()

# Create Two Columns for Inputs
col1, col2 = st.columns(2)

with col1:
    st.header("🏢 1. Site Environment & Targets")
    site_type = st.selectbox(
        "Installation Typology (Sets System Voc Limit)",
        options=["Industrial Rooftop / Solar Farm (1500V Max)", "Residential Rooftop (1000V Max)"]
    )
    site_mode = "roof_factory" if "1500V" in site_type else "roof_residential"
    
    min_temp = st.number_input("Lowest Ambient Temperature at Site (°C)", value=15.0, format="%.1f")
    target_site_panels = st.number_input("Target Total Site Panels to Install", min_value=1, value=4224, step=1)
    total_inverters = st.number_input("Total Number of Inverters on Site (Units)", min_value=1, value=6, step=1)

    has_target_ratio = st.checkbox("Apply Target DC/AC Plant Ratio Cap Limit?", value=True)
    if has_target_ratio:
        target_ratio_limit = st.number_input("Target Max DC/AC Plant Ratio Limit", min_value=0.1, value=1.25, format="%.2f")
    else:
        target_ratio_limit = None

    st.header("📐 2. PV Module Specifications")
    panel_brand = st.text_input("PV Module Brand", value="JINKO")
    panel_model = st.text_input("PV Module Model", value="JKM630N-78HL4-BDV")
    panel_watt = st.number_input("Module Power Rating - Wp (W)", min_value=1, value=630)
    panel_voc = st.number_input("Open Circuit Voltage - Voc (V)", min_value=1.0, value=49.8, format="%.2f")
    panel_vmp = st.number_input("Max Power Voltage - Vmp (V)", min_value=1.0, value=41.6, format="%.2f")
    temp_coeff_voc = st.number_input("Temperature Coefficient of Voc (%/°C)", value=-0.28, format="%.4f")
    panel_isc = st.number_input("Short Circuit Current - Isc (A)", min_value=1.0, value=14.0, format="%.2f")
    panel_imp = st.number_input("Max Power Current - Imp (A)", min_value=1.0, value=13.2, format="%.2f")

with col2:
    st.header("⚡ 3. Inverter Electrical Limits")
    inv_brand = st.text_input("Inverter Brand", value="SUNGROW")
    inv_model = st.text_input("Inverter Model", value="SG350HX-20")
    inv_max_vdc = st.number_input("Max DC Input Voltage (V)", min_value=1.0, value=1500.0, format="%.2f")
    inv_start_v = st.number_input("Start-up Input Voltage (V)", min_value=1.0, value=200.0, format="%.2f")
    inv_min_mppt = st.number_input("Minimum MPPT Voltage (V)", min_value=1.0, value=180.0, format="%.2f")
    inv_max_ac = st.number_input("Inverter Rated Output AC Power (kW)", min_value=1.0, value=320.0, format="%.2f")
    
    col_i1, col_i2 = st.columns(2)
    with col_i1:
        inv_max_mppt_current = st.number_input("Max. Input Current per MPPT (A)", min_value=1.0, value=30.0, format="%.2f")
    with col_i2:
        inv_max_isc_current = st.number_input("Max. Short Circuit Current per MPPT (A)", min_value=1.0, value=40.0, format="%.2f")
    
    col_ratio1, col_ratio2 = st.columns(2)
    with col_ratio1:
        min_ratio = st.number_input("Min Allowed DC/AC Ratio", min_value=0.1, value=0.85, format="%.2f")
    with col_ratio2:
        max_ratio = st.number_input("Max Allowed DC/AC Ratio", min_value=0.1, value=1.35, format="%.2f")
        
    num_mppt = st.number_input("Number of MPPT Inputs available", min_value=1, max_value=24, value=16, step=1)

st.divider()

# Section 4: Dynamic MPPT Configuration with Individual Orientations
st.header("🧭 4. MPPT & String Routing Rules")
st.caption("Specify active strings and their orientation for each MPPT channel. System will auto-drop or trim while guarding your DC/AC limits.")

mppt_layout_input = {}
mppt_cols = st.columns(2)

for i in range(int(num_mppt)):
    col_idx = i % 2
    with mppt_cols[col_idx]:
        st.subheader(f"MPPT Inputs #{i+1}")
        c1, c2 = st.columns(2)
        with c1:
            strings = st.number_input(f"Number of Active Strings (MPPT {i+1})", min_value=0, max_value=20, value=2 if i < 15 else 0, key=f"str_{i}", step=1)
        with c2:
            orientation = st.selectbox(f"Orientation Direction (MPPT {i+1})", options=["South", "North", "East", "West"], key=f"ori_{i}")
        
        mppt_layout_input[f"MPPT_{i+1}"] = {"num_strings": strings, "orientation": orientation}

st.divider()

# Calculation Button
if st.button("🚀 Calculate & Generate Detailed PV Module Connection Matrix", type="primary", use_container_width=True):
    
    # --- Localized Temperature Correction Math ---
    vocab_max_temp_corrected = panel_voc * (1 + (temp_coeff_voc / 100.0) * (min_temp - 25.0))
    limit_system_voltage = 1500.0 if site_mode == "roof_factory" else 1000.0
    max_allowed_voltage = min(limit_system_voltage, inv_max_vdc)
    
    max_panels_allowed = math.floor(max_allowed_voltage / vocab_max_temp_corrected)
    target_min_voltage = max(inv_start_v, inv_min_mppt)
    min_panels_allowed = math.ceil(target_min_voltage / panel_vmp)

    # --- Target Panel Math & Ratio Ceiling ---
    effective_target_site_panels = target_site_panels
    upper_ratio_bound = target_ratio_limit if (has_target_ratio and target_ratio_limit) else max_ratio

    # Global Max Cap verification based on parameters
    max_panels_by_ratio = math.floor((upper_ratio_bound * inv_max_ac * 1000) / panel_watt) * total_inverters
    if effective_target_site_panels > max_panels_by_ratio:
        effective_target_site_panels = max_panels_by_ratio

    strings_per_inv = sum([d["num_strings"] for d in mppt_layout_input.values()])
    total_site_strings_slots = strings_per_inv * int(total_inverters)

    # --- Symmetrical Pre-Fill Base Math ---
    ideal_base_size = effective_target_site_panels // total_site_strings_slots
    if ideal_base_size % 2 != 0:
        ideal_base_size += 1
    
    ideal_base_size = min(max_panels_allowed - (max_panels_allowed % 2), max(min_panels_allowed + (min_panels_allowed % 2), ideal_base_size))

    # Pre-fill all allocated placeholder tracks
    global_strings_manifest = []
    for inv_idx in range(int(total_inverters)):
        inv_name = f"INVERTER {str(inv_idx+1).zfill(2)}"
        for mppt_id, data in mppt_layout_input.items():
            for s_idx in range(data["num_strings"]):
                global_strings_manifest.append({
                    "inverter_name": inv_name,
                    "mppt_id": mppt_id,
                    "orientation": data["orientation"],
                    "panels": ideal_base_size
                })

    # --- Ratio Check Guard Loop: Check if initial fill violates Max Ratio limit ---
    for inv_idx in range(int(total_inverters)):
        inv_name = f"INVERTER {str(inv_idx+1).zfill(2)}"
        inv_strings = [s for s in global_strings_manifest if s["inverter_name"] == inv_name]
        inv_panels = sum([s["panels"] for s in inv_strings])
        inv_ratio = (inv_panels * panel_watt) / (inv_max_ac * 1000.0)
        
        # If filling max even panels breaches upper limit, forcefully step down size for this unit by 2 panels
        while inv_ratio > upper_ratio_bound and ideal_base_size > min_panels_allowed:
            for s in inv_strings:
                if s["panels"] - 2 >= min_panels_allowed:
                    s["panels"] -= 2
            inv_panels = sum([s["panels"] for s in inv_strings])
            inv_ratio = (inv_panels * panel_watt) / (inv_max_ac * 1000.0)

    current_total_filled = sum([s["panels"] for s in global_strings_manifest])
    imbalance = current_total_filled - effective_target_site_panels

    # --- SMART TRIMMING WITH RATIO GUARDS ---
    if imbalance > 0:
        # Loop A: Drop entire strings down to 0, but check Min Ratio boundary condition first
        for s in reversed(global_strings_manifest):
            if imbalance >= ideal_base_size:
                # Compute hypothetical ratio if we drop this specific string
                inv_name = s["inverter_name"]
                inv_strings = [st_obj for st_obj in global_strings_manifest if st_obj["inverter_name"] == inv_name]
                hypothetical_panels = sum([st_obj["panels"] for st_obj in inv_strings]) - ideal_base_size
                hypothetical_ratio = (hypothetical_panels * panel_watt) / (inv_max_ac * 1000.0)
                
                # Only execute drop if it doesn't break the lower threshold guard limit
                if hypothetical_ratio >= min_ratio:
                    imbalance -= ideal_base_size
                    s["panels"] = 0
            else:
                break

        # Loop B: Trim remaining excess in EVEN pairs (-2) from active strings with Ratio verification
        for s in reversed(global_strings_manifest):
            if imbalance < 2:
                break
            if s["panels"] > 0 and s["panels"] - 2 >= min_panels_allowed:
                inv_name = s["inverter_name"]
                inv_strings = [st_obj for st_obj in global_strings_manifest if st_obj["inverter_name"] == inv_name]
                hypothetical_panels = sum([st_obj["panels"] for st_obj in inv_strings]) - 2
                hypothetical_ratio = (hypothetical_panels * panel_watt) / (inv_max_ac * 1000.0)
                
                if hypothetical_ratio >= min_ratio:
                    s["panels"] -= 2
                    imbalance -= 2

        # Loop C: Worst Case Odd Resolution (-1)
        for s in reversed(global_strings_manifest):
            if imbalance <= 0:
                break
            if s["panels"] > 0 and s["panels"] - 1 >= min_panels_allowed:
                s["panels"] -= 1
                imbalance -= 1

    elif imbalance < 0:
        # Add Even Pairs (+2) up to Max Ratio limits
        for s in global_strings_manifest:
            if s["panels"] > 0:
                if imbalance > -2:
                    break
                inv_name = s["inverter_name"]
                inv_strings = [st_obj for st_obj in global_strings_manifest if st_obj["inverter_name"] == inv_name]
                hypothetical_panels = sum([st_obj["panels"] for st_obj in inv_strings]) + 2
                hypothetical_ratio = (hypothetical_panels * panel_watt) / (inv_max_ac * 1000.0)
                
                if s["panels"] + 2 <= max_panels_allowed and hypothetical_ratio <= upper_ratio_bound:
                    s["panels"] += 2
                    imbalance += 2
                    
        # Add single (+1) panel if required
        for s in global_strings_manifest:
            if s["panels"] > 0:
                if imbalance >= 0:
                    break
                if s["panels"] + 1 <= max_panels_allowed:
                    s["panels"] += 1
                    imbalance += 1

    # --- Group Data Back into Matrix presentation Architecture ---
    unique_sizes_found = set()
    inverter_grouped_data = {}
    
    for s in global_strings_manifest:
        inv = s["inverter_name"]
        if inv not in inverter_grouped_data:
            inverter_grouped_data[inv] = {"strings_list": [], "counts_by_size": {}}
        
        if s["panels"] > 0:
            inverter_grouped_data[inv]["strings_list"].append(s["panels"])
            inverter_grouped_data[inv]["counts_by_size"][s["panels"]] = inverter_grouped_data[inv]["counts_by_size"].get(s["panels"], 0) + 1
            unique_sizes_found.add(s["panels"])

    sorted_header_sizes = sorted(list(unique_sizes_found))
    matrix_presentation_rows = []
    max_strings_length = strings_per_inv

    total_site_strings = 0
    total_site_panels_calculated = 0
    total_site_dc_power = 0.0
    total_site_ac_power = int(total_inverters) * inv_max_ac

    for inv_idx in range(int(total_inverters)):
        inv_name = f"INVERTER {str(inv_idx+1).zfill(2)}"
        r = inverter_grouped_data.get(inv_name, {"strings_list": [], "counts_by_size": {}})
        
        r["strings_list"].sort(reverse=True)
        inv_panels_sum = sum(r["strings_list"])
        inv_dc_power = (inv_panels_sum * panel_watt) / 1000.0
        inv_dc_ac_ratio = inv_dc_power / inv_max_ac if inv_max_ac > 0 else 0.0

        total_site_strings += len(r["strings_list"])
        total_site_panels_calculated += inv_panels_sum
        total_site_dc_power += inv_dc_power

        row_dict = {"NO.OF INVERTERS": inv_name}
        
        for idx in range(max_strings_length):
            col_name = f"STR_{idx+1} (Size)"
            if idx < len(r["strings_list"]):
                row_dict[col_name] = r["strings_list"][idx]
            else:
                row_dict[col_name] = ""

        for size in sorted_header_sizes:
            col_header = f"Size: {size} (Qty)"
            row_dict[col_header] = r["counts_by_size"].get(size, "")

        row_dict["TOTAL STRINGS"] = len(r["strings_list"])
        row_dict["TOTAL PV MODULES"] = inv_panels_sum
        row_dict["PV DC POWER (kWp)"] = round(inv_dc_power, 2)
        row_dict["INVERTER DC/AC RATIO"] = f"{inv_dc_ac_ratio:.2f}"
        
        matrix_presentation_rows.append(row_dict)

    global_site_ratio = total_site_dc_power / total_site_ac_power if total_site_ac_power > 0 else 0.0

    # Build Bottom Summary Total Row
    total_row_dict = {
        "NO.OF INVERTERS": "TOTAL SITE SUMMARY",
        "TOTAL STRINGS": total_site_strings,
        "TOTAL PV MODULES": total_site_panels_calculated,
        "PV DC POWER (kWp)": round(total_site_dc_power, 2),
        "INVERTER DC/AC RATIO": f"{global_site_ratio:.2f} (GLOBAL)"
    }
    
    for idx in range(max_strings_length):
        total_row_dict[f"STR_{idx+1} (Size)"] = ""
    for size in sorted_header_sizes:
        total_row_dict[f"Size: {size} (Qty)"] = sum([inverter_grouped_data.get(inv, {"counts_by_size": {}})["counts_by_size"].get(size, 0) for inv in inverter_grouped_data])

    matrix_presentation_rows.append(total_row_dict)

    # --- UI Rendering Execution ---
    st.header("📋 PV MODULE CONNECTION DETAIL Matrix")
    st.write(f"**PV MODULE BRAND :** {panel_brand.upper()} &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; **MODEL :** {panel_model.upper()}")
    st.write(f"**INVERTER BRAND :** {inv_brand.upper()} &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; **MODEL :** {inv_model.upper()}")
    
    df_presentation = pd.DataFrame(matrix_presentation_rows)
    st.dataframe(df_presentation, use_container_width=True)

st.caption("Engineered Sizing Suite — Bottom-Up Even Optimization with strict DC/AC Overload/Underload Ratio Guards.")