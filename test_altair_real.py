import pandas as pd
import altair as alt
import sys
import os

# Append project dir so we can import utils
sys.path.append('c:/repo/LapOptimizer')
from utils import ResultManager, TrackManager

rm = ResultManager()
tm = TrackManager()

# Load first run
history = rm.get_all_results()
if not history:
    print("No history")
    sys.exit(1)

run_id = history[0]['run_id']
track_name = history[0]['track']
label = "run1"

df = rm.load_telemetry(run_id=run_id)
if df is None:
    print("No telemetry")
    sys.exit(1)

combined_df = pd.DataFrame({
    'x': df['x'],
    'y': df['y'],
    's': df['s'],
    'u_kmh': df['u'] * 3.6,
    'time': df['time'],
    'run': label,
    'idx': range(len(df['x']))
})

min_x, max_x = combined_df['x'].min(), combined_df['x'].max()
min_y, max_y = combined_df['y'].min(), combined_df['y'].max()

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
domain_y = [mid_y + max_range/2, mid_y - max_range/2]

track_data = tm.load_track_data(track_name)
limits_layers = []

if track_data:
    df_left = pd.DataFrame({'x': track_data['left']['x'], 'y': track_data['left']['y']})
    df_right = pd.DataFrame({'x': track_data['right']['x'], 'y': track_data['right']['y']})
    
    l_layer = alt.Chart(df_left).mark_line(strokeDash=[5,5]).encode(
            x=alt.X('x', scale=alt.Scale(domain=domain_x)),
            y=alt.Y('y', scale=alt.Scale(domain=domain_y)),
            color=alt.value('gray')
    )
    r_layer = alt.Chart(df_right).mark_line(strokeDash=[5,5]).encode(
            x=alt.X('x', scale=alt.Scale(domain=domain_x)),
            y=alt.Y('y', scale=alt.Scale(domain=domain_y)),
            color=alt.value('gray')
    )
    limits_layers = [l_layer, r_layer]

hover = alt.selection_point(
    name="hover_pt",
    fields=['idx'], 
    nearest=True, 
    on='mouseover', 
    empty=False,
    clear='mouseout'
)

color_scale = alt.Scale(scheme='category10')

map_base = alt.Chart(combined_df).encode(
    x=alt.X('x', axis=None, title='', scale=alt.Scale(domain=domain_x)),
    y=alt.Y('y', axis=None, title='', scale=alt.Scale(domain=domain_y))
)
map_scatter = map_base.mark_circle(size=30).encode(
    color=alt.Color('run', scale=color_scale),
    tooltip=['run', 's', 'time', 'u_kmh'],
    opacity=alt.condition(hover, alt.value(1), alt.value(0.1))
)
map_point = map_base.mark_circle(size=100).encode(
    color=alt.value('red')
).transform_filter(hover)

layers = []
if limits_layers:
    layers.extend(limits_layers)
layers.append(map_scatter)
layers.append(map_point)

map_layer = alt.layer(*layers).properties(
    title=f"Track Map & Trajectory: {track_name}",
    width=600,
    height=600
).add_params(hover).interactive()

telem_base = alt.Chart(combined_df).encode(
    x=alt.X('s', title='Distance (m)'),
    y=alt.Y('u_kmh', title='Speed (km/h)'),
    color=alt.Color('run', scale=color_scale)
).properties(
    title="Speed vs Distance",
    width=600,
    height=400
)

telem_line = telem_base.mark_line()

telem_point = telem_base.mark_circle(size=100).encode(
    tooltip=['run', 'u_kmh', 's', 'time']
).transform_filter(hover)

telem_rule = alt.Chart(combined_df).encode(
    x=alt.X('s', title='Distance (m)'),
    color=alt.value('gray')
).mark_rule().transform_filter(hover)

telem_layer = (telem_line + telem_point + telem_rule)

final_chart = alt.vconcat(
    map_layer,
    telem_layer
).configure_title(
    fontSize=20,
    anchor='start',
    color='gray'
)

final_chart.save('debug_chart.html')
print("Chart saved to debug_chart.html")
