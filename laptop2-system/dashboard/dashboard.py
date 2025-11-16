import dash
from dash import dcc, html, Input, Output, State
import dash_bootstrap_components as dbc
import plotly.graph_objects as go
import pandas as pd
import requests
import asyncio
import websockets
import json
from threading import Thread

# --- Configuration ---
API_BASE_URL = "http://127.0.0.1:8000"
WEBSOCKET_URL = "ws://127.0.0.1:8000/ws/updates"

# --- Tag Definitions ---
# This dictionary helps categorize tags for visualization
TAG_DEFINITIONS = {
    'DIGITAL': ['PM_RUN_FB', 'PM_TRIP_FB', 'PM_LR_STATUS', 'VP_RUN_FB', 'VP_TRIP_FB', 'VP_LR_FB',
                'FEED_VALVE_OPEN_FB', 'FEED_VALVE_CLOSE_FB', 'CYLINDER_OPEN_FB', 'CYLINDER_CLOSE_FB',
                'BC_RUN_FB', 'BC_TRIP_FB', 'BC_REMOTE_FB', 'SYSTEM_FAULT_FB', 'SYSTEM_READY',
                'OPERATOR_START_PB', 'EMG_STOP', 'CYCLE_AUTO', 'FAULT_RESET', 'PM_VFD_FWD_START_DO',
                'VACUUM_PUMP_START_DO', 'CONVEYOR_START_DO', 'FEED_VALVE_OPEN_DO',
                'DISCHARGE_CYLINDER_OPEN_DO', 'VACUUM_INLET_VALVE_OPEN_DO', 'VACUUM_BREAK_VALVE_DO'],
    'ANALOG': ['VACUUM_AT_HEADER', 'VACUUM_AT_PM', 'PM_VFD_SPEED_FB', 'VACUUM_PUMP_SPEED_FB'],
    'TIMERS': ['MIXING_TIME_SP', 'CRYSTALISATION_TIME_SP', 'CYCLE_TIME_SP', 'DROPING_TIME_R1_SP',
               'DROPING_TIME_F1_SP', 'DROPING_TIME_R2', 'PM_VFD_SP', 'NO_OF_CYCLES_SP',
               'TOTAL_CYCLE_COUNT', 'REMAINING_CYCLE_TIME', 'REMAINING_MIXING_TIME',
               'REMAINING_CRYSTALISATION_TIME', 'REMAINING_DROPING_TIME_R1', 'REMAINING_DROPING_TIME_F1',
               'REMAINING_DROPING_TIME_R2', 'CYCLE_COUNT', 'REMAINING_PM_TIME'],
    'STATUS': ['STATUS']
}

# --- Dash App Initialization ---
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.DARKLY], suppress_callback_exceptions=True)

# --- App Layout ---
app.layout = dbc.Container([
    dcc.Store(id='live-data-store', data={}),
    dcc.Interval(id='interval-component', interval=2*1000, n_intervals=0), # 2-second interval

    html.H1("Powder Maker - Real-Time PLC Dashboard", className="text-center my-4"),

    dbc.Tabs(id="tabs-main", active_tab='tab-status', children=[
        dbc.Tab(label='System Status', tab_id='tab-status'),
        dbc.Tab(label='Digital Signals', tab_id='tab-digital'),
        dbc.Tab(label='Analog Signals', tab_id='tab-analog'),
        dbc.Tab(label='Timers & Counters', tab_id='tab-timers'),
    ]),

    html.Div(id='tabs-content', className="p-4")
], fluid=True)

# --- Tab Content Rendering ---
@app.callback(Output('tabs-content', 'children'),
              Input('tabs-main', 'active_tab'))
def render_tab_content(tab):
    if tab == 'tab-status':
        return html.Div([
            # Create a placeholder for the status card
            dbc.Card(id='status-card', body=True, className="text-center"),
        ])
    elif tab == 'tab-digital':
        return html.Div(id='digital-signals-grid', children=[])
    elif tab == 'tab-analog':
        return html.Div(id='analog-charts-grid', children=[])
    elif tab == 'tab-timers':
        return html.Div(id='timers-grid', children=[])

# --- Live Data Handling ---
def create_data_update_callback(tag_type):
    def update_layout(n, stored_data):
        if not stored_data:
            return []

        children = []
        if tag_type == 'digital':
            children = create_digital_indicators(stored_data)
        elif tag_type == 'analog':
            children = create_analog_charts(stored_data)
        elif tag_type == 'timers':
            children = create_timer_widgets(stored_data)

        return children
    return update_layout

# --- UI Component Creation ---
def create_digital_indicators(data):
    indicators = []
    for tag in TAG_DEFINITIONS['DIGITAL']:
        tag_data = data.get(tag, {})
        value = tag_data.get('value', 'false').lower() == 'true'
        color = "success" if value else "danger"

        indicators.append(
            dbc.Col(dbc.Card([
                html.H5(tag, className="card-title"),
                dbc.CardBody("ON" if value else "OFF", className=f"text-white bg-{color}")
            ]), width=3, className="mb-4")
        )
    return [dbc.Row(indicators)]

def create_analog_charts(data):
    charts = []
    for tag in TAG_DEFINITIONS['ANALOG']:
        charts.append(
            dbc.Col(dcc.Graph(id=f'chart-{tag}'), width=6, className="mb-4")
        )
    return [dbc.Row(charts)]

def create_timer_widgets(data):
    widgets = []
    for tag in TAG_DEFINITIONS['TIMERS']:
        tag_data = data.get(tag, {})
        value = tag_data.get('value', '0')

        widgets.append(
            dbc.Col(dbc.Card([
                html.H5(tag, className="card-title"),
                dbc.CardBody(html.H3(value, className="card-text text-center"))
            ]), width=3, className="mb-4")
        )
    return [dbc.Row(widgets)]

# --- Dynamic Callback Registration ---
# We need to register callbacks for each chart dynamically
def create_chart_update_callback(tag):
    def update_chart(n, stored_data):
        # Placeholder for historical data fetching
        df = pd.DataFrame({'ts': [], 'value': []})

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=df['ts'], y=df['value'], mode='lines+markers', name=tag))
        fig.update_layout(
            title=f'Live Trend: {tag}',
            template='plotly_dark',
            xaxis_title='Timestamp',
            yaxis_title='Value'
        )
        return fig
    return update_chart

# Register callbacks for each analog chart
for tag in TAG_DEFINITIONS['ANALOG']:
    app.callback(
        Output(f'chart-{tag}', 'figure'),
        [Input('interval-component', 'n_intervals'),
         Input('live-data-store', 'data')]
    )(create_chart_update_callback(tag))


# --- Data Update Callbacks ---
app.callback(
    Output('digital-signals-grid', 'children'),
    [Input('interval-component', 'n_intervals'),
     Input('live-data-store', 'data')]
)(create_data_update_callback('digital'))

app.callback(
    Output('analog-charts-grid', 'children'),
    [Input('interval-component', 'n_intervals'),
     Input('live-data-store', 'data')]
)(create_data_update_callback('analog'))

app.callback(
    Output('timers-grid', 'children'),
    [Input('interval-component', 'n_intervals'),
     Input('live-data-store', 'data')]
)(create_data_update_callback('timers'))


# --- Status Card Update ---
@app.callback(
    Output('status-card', 'children'),
    [Input('interval-component', 'n_intervals'),
     Input('live-data-store', 'data')]
)
def update_status_card(n, stored_data):
    if not stored_data or 'STATUS' not in stored_data:
        return html.H3("Awaiting data...")

    status = stored_data['STATUS'].get('value', 'UNKNOWN')

    # Determine color based on status
    if "fault" in status.lower():
        color = "danger"
    elif "ready" in status.lower():
        color = "success"
    else:
        color = "primary"

    return [
        html.H4("System Status", className="card-title"),
        dbc.CardBody(html.H2(status, className=f"card-text text-white bg-{color}"))
    ]

# --- WebSocket Client (Runs in a separate thread) ---
def websocket_client():
    async def listen():
        while True:
            try:
                async with websockets.connect(WEBSOCKET_URL) as websocket:
                    print("Connected to WebSocket server.")
                    while True:
                        message = await websocket.recv()
                        data = json.loads(message)

                        # Reformat data for the dcc.Store
                        latest_values = {item['tag']: {'value': item['value'], 'timestamp': item['timestamp']} for item in data.get('latest_values', [])}

                        # This is a bit of a hack to update the Dash app from another thread
                        # In a production scenario, a more robust solution like Redis would be better
                        with open("live_data.json", "w") as f:
                            json.dump(latest_values, f)

            except Exception as e:
                print(f"WebSocket connection error: {e}. Retrying in 5 seconds...")
                await asyncio.sleep(5)

    asyncio.run(listen())

@app.callback(
    Output('live-data-store', 'data'),
    Input('interval-component', 'n_intervals'),
    prevent_initial_call=True
)
def update_data_store(n):
    try:
        with open("live_data.json", "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

# --- Main Entry Point ---
if __name__ == '__main__':
    # Start the WebSocket client in a background thread
    ws_thread = Thread(target=websocket_client, daemon=True)
    ws_thread.start()

    app.run(debug=True, port=8050)
