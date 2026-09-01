import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from utils import FastestLapWrapper, TrackManager, VehicleManager, ResultManager, DATABASE_DIR
from plot_generator import generate_track_plot
import os

st.set_page_config(page_title="Simulation", page_icon="⏱️", layout="wide")

st.title("⏱️ Optimal Lap Time Simulation")

# --- Setup ---
wrapper = FastestLapWrapper()
tm = TrackManager()
vm = VehicleManager()

if wrapper.mock_mode:
    st.warning("⚠️ **MOCK MODE ACTIVE**: The `fastest_lap` library was not found. Simulations are generating fake data for visualization testing only.")

# --- session_state initialization ---
if 'sim_results' not in st.session_state:
    st.session_state.sim_results = {}

# --- Sidebar Controls ---
with st.sidebar:
    st.header("Configuration")
    
    # Track Selection
    track_names = tm.list_tracks()
    track_name = st.selectbox("Select Track", track_names)
    
    st.divider()
    
    # Multiple Vehicle Selection
    st.subheader("Vehicles")
    vehicles_map = vm.list_vehicles()
    
    # Create flat list of vehicles for multiselect: "type / filename"
    available_vehicles = []
    for v_type, files in vehicles_map.items():
        for f in files:
            available_vehicles.append(f"{v_type} / {f}")
    
    selected_vehicles_raw = st.multiselect(
        "Select Vehicles", 
        available_vehicles,
        default=available_vehicles[:1] if available_vehicles else []
    )
    
    st.divider()
    run_btn = st.button("🚀 Run Simulation", type="primary")

# --- Logic ---

if run_btn:
    # Validation
    if not track_name:
        st.error("Please select a track.")
        st.stop()
    if not selected_vehicles_raw:
        st.error("Please select at least one vehicle.")
        st.stop()

    results = {}
    
    def run_sim(v_type, v_file, label):
        # Prepare paths
        track_xml = tm.get_track_xml_path(track_name)
        vehicle_xml = os.path.join(DATABASE_DIR, f"vehicles/{v_type}/{v_file}")
            
        # Load and Run
        try:
            # We need unique names for the vehicle instance in the lib
            wrapper.create_vehicle(label, vehicle_xml)
            wrapper.create_track(track_name, track_xml) 
            return wrapper.optimize(label, track_name)
        except Exception as e:
            print(f"Error in run_sim for {v_file}: {e}")
            return None

    with st.spinner("Running Simulations..."):
        try:
            for idx, v_raw in enumerate(selected_vehicles_raw):
                v_type, v_file = v_raw.split(" / ")
                label = f"car_{idx}"
                res = run_sim(v_type, v_file, label)
                if res is not None:
                    results[v_file] = res
                    # Auto-save results
                    try:
                        rm = ResultManager()
                        run_id = rm.save_run(v_file, track_name, res)
                        print(f"[OK] Saved telemetry for {v_file} (ID: {run_id})")
                    except Exception as e:
                        st.error(f"Failed to save results for {v_file}: {e}")
                        print(f"Failed to auto-save results for {v_file}: {e}")
                        import traceback
                        traceback.print_exc()
                else:
                    st.warning(f"⚠️ Simulation failed for {v_file}. Skipping.")
                
            st.session_state.sim_results = results
            
        except Exception as e:
            st.error(f"Simulation loop crashed: {e}")

# --- Visualization ---

if st.session_state.sim_results:
    results = st.session_state.sim_results
    
    # 1. Summary Table
    st.subheader("📊 Results Summary")
    summary_data = []

    def format_time(seconds):
        m = int(seconds // 60)
        s = seconds % 60
        return f"{m:02d}:{s:06.3f}"

    for name, res in results.items():
        if res is None: continue
        summary_data.append({
            "Vehicle": name,
            "Lap Time": format_time(res['time'][-1]),
            "Max Speed (km/h)": f"{max(res['u']) * 3.6:.2f}"
        })
    st.table(pd.DataFrame(summary_data))
    
    # --- Export Section ---
    st.subheader("📥 Export High-Quality Plots")
    st.markdown("Generate publication-quality matplotlib plots for each vehicle")
    
    # Create columns for export buttons
    cols = st.columns(min(len(results), 4))  # Max 4 columns
    
    for idx, (name, res) in enumerate(results.items()):
        if res is None:
            continue
            
        col_idx = idx % 4
        with cols[col_idx]:
            # Generate filename
            safe_name = name.replace('.xml', '').replace(' ', '_')
            filename = f"{track_name}_{safe_name}_plot.png"
            
            # Generate plot data on-demand
            try:
                # Get track coordinates
                track_coords = wrapper.get_track_coordinates(track_name)
                
                # Generate plot
                img_buffer = generate_track_plot(
                    vehicle_name=name,
                    track_name=track_name,
                    run_data=res,
                    track_coords=track_coords,
                    dpi=150
                )
                
                # Single download button
                st.download_button(
                    label=f"📥 Export {name}",
                    data=img_buffer,
                    file_name=filename,
                    mime="image/png",
                    key=f"download_{idx}"
                )
                
            except Exception as e:
                st.error(f"Error: {e}")
    
    # --- Export All Vehicles Comparison ---
    if len(results) > 1:  # Only show if there are multiple vehicles
        st.markdown("---")
        st.markdown("### 🏁 Export Comparison Plot")
        
        try:
            # Filter out None results
            valid_results = {name: res for name, res in results.items() if res is not None}
            
            if len(valid_results) > 1:
                # Get track coordinates
                track_coords = wrapper.get_track_coordinates(track_name)
                
                # Import comparison function
                from plot_generator import generate_comparison_plot
                
                # Generate comparison plot
                comparison_buffer = generate_comparison_plot(
                    track_name=track_name,
                    results_dict=valid_results,
                    track_coords=track_coords,
                    dpi=150
                )
                
                # Show stats to confirm difference
                lap_times = [res['time'][-1] for res in valid_results.values()]
                diff_t = max(lap_times) - min(lap_times)
                st.info(f"📊 Comparing {len(valid_results)} vehicles. Lap time spread: {diff_t:.3f}s")

                # Single download button for comparison
                st.download_button(
                    label=f"📥 Export All Vehicles Comparison",
                    data=comparison_buffer,
                    file_name=f"{track_name}_comparison.png",
                    mime="image/png",
                    key="download_comparison"
                )
        except Exception as e:
            st.error(f"Error generating comparison: {e}")
    
    st.divider()
    
    # --- Interactive Telemetry (Plotly) ---
    st.markdown("### 📊 Interactive Telemetry")
    
    valid_results = {name: res for name, res in results.items() if res is not None}
    if not valid_results:
        st.error("No simulations succeeded. Please check your configuration or logs.")
        st.stop()
        
    has_multiple = len(valid_results) > 1
    
    # --- Process Telemetry & Channels ---
    processed_runs = {}
    all_available_vars = set()
    
    for name, res in valid_results.items():
        s = np.array(res['s'])
        u = np.array(res['u'])
        time = np.array(res['time'])
        x = np.array(res['x'])
        y = np.array(res['y'])
        u_kmh = u * 3.6
        
        # Derived Channels
        dt = np.gradient(time)
        dt[dt == 0] = 1e-5
        ax_g = pd.Series((np.gradient(u) / dt) / 9.81).rolling(7, center=True, min_periods=1).mean().to_numpy()
        
        dx = np.gradient(x)
        dy = np.gradient(y)
        d2x = np.gradient(dx)
        d2y = np.gradient(dy)
        denom = (dx**2 + dy**2)**1.5
        denom[denom == 0] = 1e-5
        curvature = pd.Series(np.abs(dx * d2y - dy * d2x) / denom).rolling(7, center=True, min_periods=1).mean().to_numpy()
        ay_g = pd.Series(((u**2) * curvature) / 9.81).rolling(7, center=True, min_periods=1).mean().to_numpy()
        
        channels = {
            'Speed (km/h)': u_kmh,
            'Longitudinal Accel (g)': ax_g,
            'Lateral Accel (g)': ay_g,
            'Curvature (1/m)': curvature,
            'Elapsed Time (s)': time,
        }
        
        all_available_vars.update(channels.keys())
        processed_runs[name] = {
            'x': x,
            'y': y,
            's': s,
            'time': time,
            'channels': channels
        }
        
    var_options = ['Speed (km/h)']
    if has_multiple:
        var_options.append('Time Delta vs Reference (s)')
    for v in ['Longitudinal Accel (g)', 'Lateral Accel (g)', 'Curvature (1/m)', 'Elapsed Time (s)']:
        if v in all_available_vars and v not in var_options:
            var_options.append(v)
    for v in sorted(all_available_vars):
        if v not in var_options:
            var_options.append(v)
            
    default_selection = ['Speed (km/h)', 'Time Delta vs Reference (s)'] if has_multiple else ['Speed (km/h)', 'Longitudinal Accel (g)', 'Lateral Accel (g)']
    default_selection = [v for v in default_selection if v in var_options]

    # Selection Box with checkboxes/multiselect for variables
    st.markdown("#### ⚙️ Select Telemetry Channels to Compare")
    selected_vars = st.multiselect(
        "Choose variables to display as comparison timeseries:",
        options=var_options,
        default=default_selection,
        key=f"sim_telem_vars_{track_name}"
    )
    
    if not selected_vars:
        st.info("👆 Please select at least one variable above to view telemetry comparison graphs.")
        n_channels = 0
        n_rows = 1
        row_heights = [1.0]
        subplot_titles = [f"📍 Circuit Map & Trajectory: {track_name}"]
    else:
        n_channels = len(selected_vars)
        n_rows = 1 + n_channels
        map_weight = 3.0
        channel_weight = 1.0
        row_weights = [map_weight] + [channel_weight] * n_channels
        total_weight = sum(row_weights)
        row_heights = [w / total_weight for w in row_weights]
        subplot_titles = [f"📍 Circuit Map & Trajectory: {track_name}"] + [f"📊 {var}" for var in selected_vars]

    fig = make_subplots(
        rows=n_rows, cols=1,
        row_heights=row_heights,
        subplot_titles=subplot_titles,
        vertical_spacing=0.05 if n_channels > 1 else 0.08,
        shared_xaxes=False
    )
        
    colors = ['#00D2BE', '#FF8700', '#E10600', '#1E41FF', '#FFF500', '#9000FF', '#00FFA3', '#FF00A0']
    
    # 1. Track Boundaries
    if track_data:
        left_x = track_data['left']['x']
        left_y = track_data['left']['y']
        right_x = track_data['right']['x']
        right_y = track_data['right']['y']
        
        fig.add_trace(
            go.Scatter(
                x=left_x, y=left_y,
                mode='lines',
                line=dict(color='rgba(160, 160, 160, 0.5)', width=1.5, dash='dash'),
                name='Track Boundary',
                hoverinfo='skip',
                showlegend=False
            ),
            row=1, col=1
        )
        fig.add_trace(
            go.Scatter(
                x=right_x, y=right_y,
                mode='lines',
                line=dict(color='rgba(160, 160, 160, 0.5)', width=1.5, dash='dash'),
                name='Track Boundary',
                hoverinfo='skip',
                showlegend=False
            ),
            row=1, col=1
        )
        
    ref_name = list(processed_runs.keys())[0]
    ref_run = processed_runs[ref_name]
    
    # 2. Add vehicle trajectories and telemetry
    for idx, (name, data) in enumerate(processed_runs.items()):
        color = colors[idx % len(colors)]
        u_kmh = data['channels']['Speed (km/h)']
        
        # Trajectory on Track Map
        fig.add_trace(
            go.Scatter(
                x=data['x'],
                y=data['y'],
                mode='lines',
                name=name,
                line=dict(color=color, width=2.5),
                legendgroup=name,
                customdata=np.stack((data['s'], u_kmh, data['time']), axis=-1),
                hovertemplate=(
                    f"<b>{name}</b><br>"
                    "Distance: %{customdata[0]:.1f} m<br>"
                    "Speed: %{customdata[1]:.1f} km/h<br>"
                    "Time: %{customdata[2]:.3f} s<extra></extra>"
                )
            ),
            row=1, col=1
        )
        
        # Dynamic Telemetry Channels
        for c_idx, var_name in enumerate(selected_vars):
            row_num = 2 + c_idx
            
            if var_name == 'Time Delta vs Reference (s)':
                interp_time = np.interp(ref_run['s'], data['s'], data['time'])
                y_vals = interp_time - ref_run['time']
                x_vals = ref_run['s']
                template = (
                    f"<b>{name} vs {ref_name}</b><br>"
                    "Distance: %{x:.1f} m<br>"
                    "Δ Time: %{y:+.3f} s<extra></extra>"
                )
                custom_d = None
            else:
                y_vals = data['channels'][var_name]
                x_vals = data['s']
                template = (
                    f"<b>{name}</b><br>"
                    "Distance: %{x:.1f} m<br>"
                    f"{var_name}: %{{y:.2f}}<br>"
                    "Time: %{customdata[0]:.3f} s<extra></extra>"
                )
                custom_d = np.stack((data['time'],), axis=-1)
                
            fig.add_trace(
                go.Scatter(
                    x=x_vals,
                    y=y_vals,
                    mode='lines',
                    name=name,
                    line=dict(color=color, width=2),
                    legendgroup=name,
                    showlegend=False,
                    customdata=custom_d,
                    hovertemplate=template
                ),
                row=row_num, col=1
            )
            
    total_height = int(650 + n_channels * 220) if n_channels > 0 else 650
    fig.update_layout(
        height=total_height,
        margin=dict(l=40, r=40, t=50, b=40),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5
        ),
        hovermode="closest"
    )
    
    # Equal aspect ratio for Track Map (inverted Y to match circuit coordinates)
    fig.update_xaxes(showgrid=False, zeroline=False, showticklabels=False, row=1, col=1)
    fig.update_yaxes(
        showgrid=False, zeroline=False, showticklabels=False,
        scaleanchor="x", scaleratio=1,
        autorange="reversed",
        row=1, col=1
    )
    
    # Axis formatting for all channel rows
    for c_idx, var_name in enumerate(selected_vars):
        row_num = 2 + c_idx
        is_last = (c_idx == n_channels - 1)
        
        fig.update_xaxes(
            title_text="Distance (m)" if is_last else "",
            showgrid=True, gridcolor="rgba(150,150,150,0.2)",
            row=row_num, col=1
        )
        
        show_zero = ('Delta' in var_name or 'Longitudinal' in var_name)
        fig.update_yaxes(
            title_text=var_name,
            showgrid=True, gridcolor="rgba(150,150,150,0.2)",
            zeroline=show_zero, zerolinecolor="rgba(255,255,255,0.4)" if show_zero else None,
            row=row_num, col=1
        )
        
    st.plotly_chart(fig, use_container_width=True)
    
elif not run_btn:
    st.info("Configure simulation in the sidebar.")
