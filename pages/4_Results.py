import streamlit as st
import pandas as pd
import numpy as np
import io
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from utils import ResultManager, FastestLapWrapper, TrackManager
from plot_generator import generate_track_plot, generate_comparison_plot

def format_laptime(seconds):
    if pd.isna(seconds) or seconds is None:
        return ""
    minutes = int(seconds // 60)
    remaining_seconds = seconds % 60
    return f"{minutes:02d}:{remaining_seconds:06.3f}"

st.set_page_config(page_title="Results Viewer", page_icon="📈", layout="wide")
st.title("📈 Simulation Results Viewer")

# Initialize Managers
rm = ResultManager()
wrapper = FastestLapWrapper()
tm = TrackManager()

# 1. Load History
history = rm.get_all_results()

if not history:
    st.info("No simulation results found. Run some simulations in the 'pages/3_Simulation.py' page first.")
    st.stop()

# Prepare Dataframe
df_history = pd.DataFrame(history)

# Process timestamp
if 'timestamp' in df_history.columns:
    df_history['timestamp'] = pd.to_datetime(df_history['timestamp'])
    df_history = df_history.sort_values('timestamp', ascending=False)
    # Format for display
    df_history['date_str'] = df_history['timestamp'].dt.strftime('%Y-%m-%d %H:%M')
else:
    df_history['date_str'] = "Unknown"

# Create formatted lap time column
df_history['lap_time_formatted'] = df_history['lap_time_s'].apply(format_laptime)

# Create a readable label
df_history['label'] = df_history.apply(
    lambda x: f"{x['date_str']} | {x['vehicle']} @ {x['track']} | {x['lap_time_formatted']}", axis=1
)

# Filters Section
st.subheader("🔍 Filters")
col_car, col_track = st.columns(2)
with col_car:
    selected_cars = st.multiselect(
        "Filter by Car:",
        options=sorted(df_history['vehicle'].unique().tolist()),
        placeholder="All Cars"
    )
with col_track:
    selected_tracks = st.multiselect(
        "Filter by Track:",
        options=sorted(df_history['track'].unique().tolist()),
        placeholder="All Tracks"
    )

# Apply filters
df_filtered = df_history.copy()
if selected_cars:
    df_filtered = df_filtered[df_filtered['vehicle'].isin(selected_cars)]
if selected_tracks:
    df_filtered = df_filtered[df_filtered['track'].isin(selected_tracks)]

# Display History Table
st.subheader("📜 History")
if df_filtered.empty:
    st.info("No simulation results match the selected filters.")
else:
    st.dataframe(
        df_filtered[['date_str', 'vehicle', 'track', 'lap_time_formatted', 'max_speed_kmh', 'run_id']],
        use_container_width=True,
        column_config={
            "date_str": "Date",
            "lap_time_formatted": "Lap Time",
            "max_speed_kmh": st.column_config.NumberColumn("Max Speed (km/h)", format="%.1f"),
        },
        hide_index=True
    )

st.divider()

# 2. Select Runs
st.subheader("🔍 Analyze & Compare")

if df_filtered.empty:
    st.info("No runs available to select. Adjust the filters to find runs.")
    selected_ids = []
else:
    default_runs = [df_filtered['run_id'].iloc[0]] if not df_filtered.empty else []
    selected_ids = st.multiselect(
        "Select runs to load:",
        options=df_filtered['run_id'].tolist(),
        default=default_runs,
        format_func=lambda x: df_history[df_history['run_id'] == x]['label'].iloc[0]
    )

if not selected_ids:
    st.info("👆 Please select one or more simulation runs above to view interactive telemetry and exports.")
else:
    loaded_data = {}
    
    # Load Data
    for run_id in selected_ids:
        record = df_history[df_history['run_id'] == run_id].iloc[0]
        vehicle_name = record['vehicle']
        track_name = record['track']
        laptime_formatted = format_laptime(record['lap_time_s'])
        run_label = f"{vehicle_name} ({laptime_formatted})"
        
        # Load telemetry
        df = rm.load_telemetry(run_id=run_id)
        
        if df is not None:
            # Structuring for Plot Generator
            loaded_data[run_label] = {
                'x': df['x'].tolist(),
                'y': df['y'].tolist(),
                'u': df['u'].tolist(), # m/s from CSV
                's': df['s'].tolist(),
                'time': df['time'].tolist(),
                'meta': record.to_dict()
            }
        else:
            st.error(f"Could not load telemetry for {run_label}. File might be missing.")

    if loaded_data:
        # Group by track (we can only compare runs on the same track)
        runs_by_track = {}
        for label, data in loaded_data.items():
            t_name = data['meta']['track']
            if t_name not in runs_by_track:
                runs_by_track[t_name] = {}
            runs_by_track[t_name][label] = data
            
        # Display per Track
        for track_name, group_data in runs_by_track.items():
            st.markdown(f"## 📍 Track: {track_name}")
            
            # --- Interactive Telemetry (Plotly) ---
            st.markdown("### 📊 Interactive Telemetry")
            
            track_data = tm.load_track_data(track_name)
            has_multiple = len(group_data) > 1
            
            # --- Process Telemetry & Channels ---
            processed_runs = {}
            all_available_vars = set()
            
            for label, d in group_data.items():
                s = np.array(d['s'])
                u = np.array(d['u'])
                time = np.array(d['time'])
                x = np.array(d['x'])
                y = np.array(d['y'])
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
                
                # Check for any extra columns in raw telemetry
                if isinstance(d.get('meta'), dict) and 'raw_df' in d:
                    for col in d['raw_df'].columns:
                        if col not in ['x', 'y', 'u', 's', 'time'] and pd.api.types.is_numeric_dtype(d['raw_df'][col]):
                            channels[col] = d['raw_df'][col].to_numpy()
                            
                all_available_vars.update(channels.keys())
                processed_runs[label] = {
                    'x': x,
                    'y': y,
                    's': s,
                    'time': time,
                    'channels': channels
                }
                
            # Build list of selectable variables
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
                key=f"telem_vars_{track_name}"
            )
            
            if not selected_vars:
                st.info("👆 Please select at least one variable above to view telemetry comparison graphs.")
                # Show only circuit map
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
            
            # 1. Track Boundaries on Map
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
            
            ref_label = list(processed_runs.keys())[0]
            ref_run = processed_runs[ref_label]
            
            # 2. Add vehicle trajectories and selected telemetry channels
            for idx, (label, data) in enumerate(processed_runs.items()):
                color = colors[idx % len(colors)]
                u_kmh = data['channels']['Speed (km/h)']
                
                # Trajectory on Track Map
                fig.add_trace(
                    go.Scatter(
                        x=data['x'],
                        y=data['y'],
                        mode='lines',
                        name=label,
                        line=dict(color=color, width=2.5),
                        legendgroup=label,
                        customdata=np.stack((data['s'], u_kmh, data['time']), axis=-1),
                        hovertemplate=(
                            f"<b>{label}</b><br>"
                            "Distance: %{customdata[0]:.1f} m<br>"
                            "Speed: %{customdata[1]:.1f} km/h<br>"
                            "Time: %{customdata[2]:.3f} s<extra></extra>"
                        )
                    ),
                    row=1, col=1
                )
                
                # Dynamic Telemetry Channel Subplots
                for c_idx, var_name in enumerate(selected_vars):
                    row_num = 2 + c_idx
                    
                    if var_name == 'Time Delta vs Reference (s)':
                        interp_time = np.interp(ref_run['s'], data['s'], data['time'])
                        y_vals = interp_time - ref_run['time']
                        x_vals = ref_run['s']
                        template = (
                            f"<b>{label} vs {ref_label.split(' ')[0]}</b><br>"
                            "Distance: %{x:.1f} m<br>"
                            "Δ Time: %{y:+.3f} s<extra></extra>"
                        )
                        custom_d = None
                    else:
                        y_vals = data['channels'][var_name]
                        x_vals = data['s']
                        template = (
                            f"<b>{label}</b><br>"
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
                            name=label,
                            line=dict(color=color, width=2),
                            legendgroup=label,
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
            
            # Formatting for all selected channel rows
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
            
            # --- Static Plots (Matplotlib) ---
            st.markdown("### 📥 High-Quality Exports")
            
            # Get track coordinates for this track
            coords = wrapper.get_track_coordinates(track_name)
            
            # 1. Comparison Plot (if > 1 run)
            if len(group_data) > 1:
                col1, col2 = st.columns([2, 1])
                with col1:
                    with st.spinner("Generating comparison plot..."):
                        buf = generate_comparison_plot(track_name, group_data, coords)
                        st.image(buf, caption="Comparison Plot", use_container_width=True)
                        
                        st.download_button(
                            label="📥 Download Comparison Plot",
                            data=buf,
                            file_name=f"{track_name}_comparison.png",
                            mime="image/png"
                        )
            
            # 2. Individual Plots
            st.markdown("#### Individual Run Exports")
            cols = st.columns(min(len(group_data), 3))
            for i, (label, d) in enumerate(group_data.items()):
                with cols[i % 3]:
                    if st.button(f"Generate {label}", key=f"gen_{i}"):
                        with st.spinner(f"Generating {label}..."):
                            buf = generate_track_plot(
                                vehicle_name=label, 
                                track_name=track_name, 
                                run_data=d, 
                                track_coords=coords
                            )
                            st.image(buf, use_container_width=True)
                            st.download_button(
                                label="📥 Download",
                                data=buf,
                                file_name=f"{label.replace(' ', '_')}.png",
                                mime="image/png",
                                key=f"dl_{i}"
                            )

    # --- Delete Section ---
    st.divider()
    with st.expander("🗑️ Manage Runs"):
        run_to_delete = st.selectbox(
            "Select run to delete:", 
            options=[""] + df_history['run_id'].tolist(),
            format_func=lambda x: "Select a run..." if x == "" else df_history[df_history['run_id'] == x]['label'].iloc[0]
        )
        
        if run_to_delete:
            if st.button("Permanently Delete", type="primary"):
                if rm.delete_run(run_to_delete):
                    st.success("Run deleted successfully!")
                    st.rerun()
                else:
                    st.error("Failed to delete run.")

