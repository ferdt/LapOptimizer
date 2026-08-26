import streamlit as st
import altair as alt
import pandas as pd
import numpy as np
import os
from utils import TrackManager, TRACKS_DIR, FastestLapWrapper

st.set_page_config(page_title="Tracks Database", page_icon="🏁", layout="wide")

st.title("🏁 Track Database")

tm = TrackManager()

tab_view, tab_prep = st.tabs(["🔍 View Tracks", "🏭 Circuit Preprocessor"])

with tab_view:
    tracks = tm.list_tracks()
    selected_track = st.selectbox("Select a Track", tracks)

    if selected_track and selected_track != "No Tracks Found":
        data = tm.load_track_data(selected_track)
        
        if data:
            st.markdown(f"### {selected_track}")
            
            # --- Prepare Data ---
            # Ensure all arrays have the same length for DataFrame
            cl_x = data['centerline']['x']
            cl_y = data['centerline']['y']
            cl_z = data['centerline']['z']
            
            # Determine minimum length
            n_points = min(len(cl_x), len(cl_y), len(cl_z))
            
            if 's' in data and len(data['s']) >= n_points:
                s_data = data['s'][:n_points]
            else:
                s_data = np.arange(n_points) # Fallback
                
            if 'banking' in data and len(data['banking']) >= n_points:
                bank_data = data['banking'][:n_points]
            else:
                bank_data = [0.0] * n_points

            df = pd.DataFrame({
                'x': cl_x[:n_points],
                'y': cl_y[:n_points],
                'z': cl_z[:n_points],
                's': s_data,
                'banking': bank_data,
                'idx': range(n_points)
            })

            # --- Calculate Domains for Equal Aspect Ratio ---
            min_x, max_x = df['x'].min(), df['x'].max()
            min_y, max_y = df['y'].min(), df['y'].max()
            
            # Add some padding (5%)
            pad_x = (max_x - min_x) * 0.05
            pad_y = (max_y - min_y) * 0.05
            
            min_x -= pad_x
            max_x += pad_x
            min_y -= pad_y
            max_y += pad_y

            range_x = max_x - min_x
            range_y = max_y - min_y
            max_range = max(range_x, range_y)
            
            mid_x = (min_x + max_x) / 2
            mid_y = (min_y + max_y) / 2
            
            domain_x = [mid_x - max_range/2, mid_x + max_range/2]
            # Y is flipped so [max, min]
            domain_y = [mid_y + max_range/2, mid_y - max_range/2]

            # --- Altair Charts ---
            
            # Shared Selector
            # We select based on the index (idx) using nearest interaction
            hover = alt.selection_point(
                fields=['idx'], 
                nearest=True, 
                on='mouseover', 
                empty=False,
                clear='mouseout'
            )

            # 1. Map Chart
            # Color by Elevation (Z)
            chart_map = alt.Chart(df).mark_circle(size=30).encode(
                x=alt.X('x', axis=None, title='', scale=alt.Scale(domain=domain_x)),
                y=alt.Y('y', axis=None, title='', scale=alt.Scale(domain=domain_y)),
                color=alt.Color('z', title='Elevation (m)', scale=alt.Scale(scheme='turbo')),
                tooltip=['s', 'x', 'y', 'z', 'banking'],
                opacity=alt.condition(hover, alt.value(1), alt.value(0.5))
            ).add_params(
                hover
            ).properties(
                title="Track Map (Color=Elevation)",
                height=500,
                width=500 # Force square plot so equal domains = equal aspect ratio
            )
            
            # 1b. Map Highlight Point (Selected)
            map_point = alt.Chart(df).mark_circle(color='red', size=100).encode(
                x='x', y='y'
            ).transform_filter(
                hover
            )
            
            map_layer = (chart_map + map_point).interactive()

            # 2. Elevation Profile
            elev_base = alt.Chart(df).encode(x=alt.X('s', title='Distance (m)'))
            
            elev_line = elev_base.mark_line(color='orange').encode(
                y=alt.Y('z', title='Elevation (m)')
            )
            
            elev_point = elev_base.mark_circle(color='red', size=100).encode(
                y='z'
            ).transform_filter(
                hover
            )
            
            elev_rule = elev_base.mark_rule(color='gray').encode(
            ).transform_filter(
                hover
            )
            
            elev_layer = (elev_line + elev_point + elev_rule).interactive()

            # 3. Banking Profile
            bank_base = alt.Chart(df).encode(x=alt.X('s', title='Distance (m)'))
            
            bank_line = bank_base.mark_line(color='purple').encode(
                y=alt.Y('banking', title='Banking (deg)')
            )
            
            bank_point = bank_base.mark_circle(color='red', size=100).encode(
                y='banking'
            ).transform_filter(
                hover
            )
            
            bank_rule = bank_base.mark_rule(color='gray').encode(
            ).transform_filter(
                hover
            )
            
            bank_layer = (bank_line + bank_point + bank_rule).interactive()

            # --- Layout ---
            # Combine Layouts
            # Map on top (or left), Profiles on bottom (or right)
            
            combined_profiles = elev_layer.properties(height=200) & bank_layer.properties(height=200)
            
            final_chart = (map_layer | combined_profiles).resolve_scale(color='independent')

            st.altair_chart(final_chart, width='stretch')
            
            st.info("Hover over any plot to see the corresponding position on the others.")

        else:
            st.error("Could not load track data. The XML might be missing or malformed.")

with tab_prep:
    st.header("🏭 Circuit Preprocessor")
    st.write(
        "Convert Google Earth Left & Right boundary KML files into a compiled track XML configuration "
        "file for the FastestLap simulation engine."
    )
    
    # Form Inputs
    prep_track_name = st.text_input(
        "Track ID / Name (lowercase, alphanumeric, no spaces)", 
        placeholder="e.g. navarra"
    ).strip().lower()
    
    left_kml = st.file_uploader("Upload Left Boundary KML file", type=["kml"])
    right_kml = st.file_uploader("Upload Right Boundary KML file", type=["kml"])
    
    col1, col2, col3 = st.columns(3)
    with col1:
        n_elements = st.number_input("Number of elements", min_value=100, max_value=5000, value=1000, step=100)
    with col2:
        is_closed = st.checkbox("Closed Circuit", value=True)
    with col3:
        mode = st.selectbox("Spacing Mode", ["equally-spaced"])
        
    if st.button("Compile Track", type="primary"):
        if not prep_track_name:
            st.error("Please enter a track name.")
        elif not left_kml or not right_kml:
            st.error("Please upload both left and right KML boundary files.")
        else:
            # Create track directory if it doesn't exist
            track_folder = os.path.join(TRACKS_DIR, prep_track_name)
            os.makedirs(track_folder, exist_ok=True)
            
            # Save uploaded KML files to target directory
            left_kml_path = os.path.join(track_folder, f"{prep_track_name}_left.kml")
            right_kml_path = os.path.join(track_folder, f"{prep_track_name}_right.kml")
            
            with open(left_kml_path, "wb") as f:
                f.write(left_kml.getbuffer())
            with open(right_kml_path, "wb") as f:
                f.write(right_kml.getbuffer())
                
            xml_file_path = os.path.join(track_folder, f"{prep_track_name}.xml")
            
            wrapper = FastestLapWrapper()
            
            if wrapper.mock_mode:
                # Mock Mode: Generate a dummy track XML that can be parsed by TrackManager
                t_vals = np.linspace(0, 2 * np.pi, 100)
                x_c = 400 * np.cos(t_vals)
                y_c = 200 * np.sin(t_vals)
                z_c = 5 * np.sin(2 * t_vals)
                
                # Normal vector for track width offsets
                dx_vals = np.gradient(x_c)
                dy_vals = np.gradient(y_c)
                lengths = np.sqrt(dx_vals**2 + dy_vals**2)
                lengths[lengths < 1e-6] = 1e-6
                nx_vals = -dy_vals / lengths
                ny_vals = dx_vals / lengths
                
                # Left/Right boundaries (10m wide)
                x_l = x_c + 5.0 * nx_vals
                y_l = y_c + 5.0 * ny_vals
                z_l = z_c
                
                x_r = x_c - 5.0 * nx_vals
                y_r = y_c - 5.0 * ny_vals
                z_r = z_c
                
                def arr_to_csv(arr):
                    return ",".join(f"{v:.4f}" for v in arr)
                
                s_vals = [0.0]
                for i in range(1, len(x_c)):
                    dist = np.sqrt((x_c[i] - x_c[i - 1])**2 + (y_c[i] - y_c[i - 1])**2)
                    s_vals.append(s_vals[-1] + dist)
                
                dummy_xml = f"""<track>
  <data>
    <arclength>{arr_to_csv(s_vals)}</arclength>
    <centerline>
      <x>{arr_to_csv(x_c)}</x>
      <y>{arr_to_csv(y_c)}</y>
      <z>{arr_to_csv(z_c)}</z>
    </centerline>
    <left_boundary>
      <x>{arr_to_csv(x_l)}</x>
      <y>{arr_to_csv(y_l)}</y>
      <z>{arr_to_csv(z_l)}</z>
    </left_boundary>
    <right_boundary>
      <x>{arr_to_csv(x_r)}</x>
      <y>{arr_to_csv(y_r)}</y>
      <z>{arr_to_csv(z_r)}</z>
    </right_boundary>
  </data>
</track>"""
                with open(xml_file_path, "w") as f:
                    f.write(dummy_xml)
                st.success(f"Mock track XML successfully generated at {xml_file_path}")
                st.balloons()
                st.rerun()
            else:
                with st.spinner("Calling FastestLap Circuit Preprocessor..."):
                    try:
                        # Construct options XML matching cleanest native specification
                        options_xml = "<options>"
                        options_xml += "    <kml_files>"
                        options_xml += f"        <left>{left_kml_path.replace(os.sep, '/')}</left>"
                        options_xml += f"        <right>{right_kml_path.replace(os.sep, '/')}</right>"
                        options_xml += "    </kml_files>"
                        options_xml += f"    <mode>{mode}</mode>"
                        options_xml += f"    <is_closed>{str(is_closed).lower()}</is_closed>"
                        options_xml += f"    <number_of_elements>{n_elements}</number_of_elements>"
                        options_xml += f"    <xml_file_name>{xml_file_path.replace(os.sep, '/')}</xml_file_name>"
                        options_xml += "    <output_variables>"
                        options_xml += "        <prefix>track/</prefix>"
                        options_xml += "    </output_variables>"
                        options_xml += "</options>"
                        
                        # Run native circuit preprocessor
                        wrapper.lib.circuit_preprocessor(options_xml)
                        
                        st.success(f"Track '{prep_track_name}' compiled successfully at {xml_file_path}!")
                        st.balloons()
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error compiling circuit: {e}")
