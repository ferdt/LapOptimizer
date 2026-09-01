import pandas as pd
import altair as alt

combined_df = pd.DataFrame({'x': [0,1], 'y': [0,1], 's': [0,1], 'u_kmh': [10,20], 'time': [0,1], 'run': ['a','a'], 'idx': [0,1]})
domain_x = [0,1]
domain_y = [0,1]
hover = alt.selection_point(name='hover_pt', fields=['idx'], nearest=True, on='mouseover', empty=False, clear='mouseout')
color_scale = alt.Scale(scheme='category10')

df_left = pd.DataFrame({'x': [0,1], 'y': [0,1]})
l_layer = alt.Chart(df_left).mark_line().encode(x=alt.X('x', scale=alt.Scale(domain=domain_x)), y=alt.Y('y', scale=alt.Scale(domain=domain_y)), color=alt.value('gray'))
limits_layers = [l_layer]

map_base = alt.Chart(combined_df).encode(x=alt.X('x', axis=None, title='', scale=alt.Scale(domain=domain_x)), y=alt.Y('y', axis=None, title='', scale=alt.Scale(domain=domain_y)))
map_scatter = map_base.mark_circle().encode(color=alt.Color('run', scale=color_scale))
map_point = map_base.mark_circle().encode(color=alt.value('red')).transform_filter(hover)
map_layer = alt.layer(*(limits_layers + [map_scatter, map_point])).add_params(hover)

telem_base = alt.Chart(combined_df).encode(x=alt.X('s'), y=alt.Y('u_kmh'), color=alt.Color('run', scale=color_scale))
telem_line = telem_base.mark_line()
telem_point = telem_base.mark_circle().encode().transform_filter(hover)
telem_rule = alt.Chart(combined_df).encode(x=alt.X('s'), color=alt.value('gray')).mark_rule().transform_filter(hover)
telem_layer = (telem_line + telem_point + telem_rule)

final_chart = alt.vconcat(map_layer, telem_layer).resolve_scale(color='shared')
print(final_chart.to_json())
