import dash
from dash import html, dcc, Input, Output, State, ctx, ALL
import plotly.graph_objects as go
import numpy as np
import uuid
import threading
import dash_bootstrap_components as dbc
import pandas as pd


from pyrpl import Pyrpl
import time


HOSTNAME = "rp-f0ab1c.local"

CALIBRATION_TO_UV = 2.0388e3


p = Pyrpl(config="", hostname=HOSTNAME, gui=False)
iq = p.rp.iq2

iq.setup(
    input="in1",
    amplitude=0.5,
    output_direct="out1",
    output_signal="quadrature",
    frequency=800e3,
    phase=0,
    acbandwidth=500,
)

iq._na_sleepcycles = 0
iq._na_averages = 0.1 / 8e-9

print("IQ module configured")

experiment = {"id": None, "measurements": []}

lock = threading.Lock()


def take_measurement(freq, samples=5, gain=16000):
    print(
        f"Setting frequency to {freq} kHz and taking {samples} samples with gain {gain}"
    )

    iq.frequency = freq * 1e3
    na_averages = iq._na_averages

    # time.sleep(0.01)

    mags = []
    phases = []

    for _ in range(samples):
        time.sleep(na_averages * 8e-9)
        signal = iq._nadata_total / na_averages
        volt_signal = signal / (2**13)

        # Calculate raw uV at the Red Pitaya
        mag_rp_uv = np.abs(volt_signal) * CALIBRATION_TO_UV

        # DIVIDE by the gain to show the value at the coil
        mag_coil_uv = mag_rp_uv / gain

        mags.append(mag_coil_uv)
        phases.append(np.angle(signal, deg=True) % 360)

    return float(np.mean(mags)), float(np.mean(phases))


app = dash.Dash(external_stylesheets=[dbc.themes.SPACELAB])
app.layout = dbc.Container(
    [
        dbc.Row([html.H2("Modular Metal Detector", className="text-center my-4")]),
        dbc.Row(
            [
                # Left Column: Controls (4 units wide)
                dbc.Col(
                    [
                        # Card 1: Instrument Settings
                        dbc.Card(
                            [
                                dbc.CardHeader("Metal Detector Controls"),
                                dbc.CardBody(
                                    [
                                        html.Label("Amplitude (V):"),
                                        dbc.Input(
                                            id="hw-amplitude",
                                            type="number",
                                            min=0,
                                            max=1.0,
                                            step=0.01,
                                            value=0.5,
                                            className="mb-3",
                                        ),
                                        html.Label("Diff Amp Gain:"),
                                        dbc.Input(
                                            id="diff-amp-gain-input",
                                            type="number",
                                            min=1,
                                            value=16000,
                                            debounce=True,
                                            className="mb-3",
                                        ),
                                        # Inside the Hardware Controls Card Body:
                                        html.Div(
                                            [
                                                html.Label("Frequencies (kHz):"),
                                                html.Div(
                                                    id="freq-input-container",
                                                    children=[
                                                        dbc.Row(
                                                            [
                                                                dbc.Col(
                                                                    dbc.Input(
                                                                        id={
                                                                            "type": "freq-input",
                                                                            "index": "init",
                                                                        },
                                                                        type="number",
                                                                        value=800,
                                                                        max=1000,
                                                                    ),
                                                                    width=8,
                                                                ),
                                                                dbc.Col(
                                                                    dbc.Button(
                                                                        "×",
                                                                        id={
                                                                            "type": "remove-freq",
                                                                            "index": "init",
                                                                        },
                                                                        color="danger",
                                                                        outline=True,
                                                                        size="sm",
                                                                    ),
                                                                    width=2,
                                                                ),
                                                                dbc.Col(
                                                                    html.Div(
                                                                        id={
                                                                            "type": "freq-status",
                                                                            "index": "init",
                                                                        }
                                                                    ),
                                                                    width=2,
                                                                ),
                                                            ],
                                                            id={
                                                                "type": "freq-row",
                                                                "index": "init",
                                                            },
                                                            className="mb-2",
                                                            align="center",
                                                        )
                                                    ],
                                                ),
                                                dbc.Button(
                                                    "+ Add Frequency",
                                                    id="add-freq-btn",
                                                    size="sm",
                                                    className="mt-2",
                                                    style={
                                                        "backgroundColor": "#f4882d",
                                                        "borderColor": "#f4882d",
                                                        "backgroundImage": "none",
                                                    },
                                                ),
                                                html.Small(
                                                    "Max 5 frequencies",
                                                    id="freq-limit-msg",
                                                    className="text-muted d-block mt-1",
                                                ),
                                            ]
                                        ),
                                    ]
                                ),
                            ],
                            className="mb-4",
                        ),
                        # Card 2: Experiment Metadata
                        dbc.Card(
                            [
                                dbc.CardHeader("Experiment"),
                                dbc.CardBody(
                                    [
                                        html.Label("Experiment Name:"),
                                        dbc.Input(
                                            id="experiment-name",
                                            type="text",
                                            placeholder="Enter name...",
                                            className="mb-3",
                                        ),
                                        html.Label("Samples per Measurement:"),
                                        dcc.Slider(
                                            id="sample-count",
                                            min=1,
                                            max=10,
                                            step=1,
                                            value=5,
                                            marks={i: str(i) for i in range(1, 11)},
                                            className="mb-4",
                                        ),
                                        dbc.Row(
                                            [
                                                dbc.Col(
                                                    dbc.Button(
                                                        "Start Experiment",
                                                        id="start-btn",
                                                        className="w-100",
                                                        style={
                                                            "backgroundColor": "#f4882d",
                                                            "borderColor": "#f4882d",
                                                            "backgroundImage": "none",
                                                        },
                                                    ),
                                                    width=12,
                                                    className="mb-2",
                                                ),
                                                dbc.Col(
                                                    dbc.Button(
                                                        "Take Measurement",
                                                        id="measure-btn",
                                                        disabled=True, 
                                                        className="w-100",
                                                        style={
                                                            "backgroundColor": "#eea970",
                                                            "borderColor": "#eea970",
                                                            "backgroundImage": "none",
                                                        },
                                                    ),
                                                    width=12,
                                                ),
                                            ],
                                            className="mb-3",
                                        ),
                                        dbc.Button(
                                            "Download CSV",
                                            id="download-btn",
                                            color="secondary",
                                            outline=True,
                                            className="w-100",
                                        ),
                                    ]
                                ),
                            ],
                            className="mb-4",
                        ),
                        # Status Card
                        dbc.Card(
                            [
                                dbc.CardBody(
                                    [
                                        html.Div(
                                            [
                                                html.B("Active: "),
                                                html.Span(
                                                    id="active-experiment-display",
                                                    children="None",
                                                ),
                                            ]
                                        ),
                                        html.Div(
                                            [
                                                html.B("Measurements: "),
                                                html.Span(
                                                    id="number-measurements-display",
                                                    children="0",
                                                ),
                                            ]
                                        ),
                                    ]
                                )
                            ]
                        ),
                    ],
                    md=4,
                ),
                # Right Column: Graphs (8 units wide)
                dbc.Col(
                    [
                        dcc.Graph(id="mag-plot", style={"height": "40vh"}),
                        dcc.Graph(id="phase-plot", style={"height": "40vh"}),
                    ],
                    md=8,
                ),
            ]
        ),
        dcc.Store(id="experiment-store"),
        dcc.Download(id="download-data"),
    ],
    fluid=True,
    style={"padding": "20px"},
)

@app.callback(
    [Output("measure-btn", "disabled"),
     Output("download-btn", "disabled")],
    Input("experiment-store", "data"),
)
def toggle_buttons(exp_data):
    is_disabled = not (exp_data and exp_data.get("id"))
    has_no_measurements = not (exp_data and exp_data.get("measurements"))
    
    return is_disabled, has_no_measurements


@app.callback(
    Output("freq-input-container", "children"),
    Input("add-freq-btn", "n_clicks"),
    Input({"type": "remove-freq", "index": ALL}, "n_clicks"),
    State("freq-input-container", "children"),
    prevent_initial_call=True,
)
def manage_freq_rows(n_add, n_remove, children):
    triggered_id = ctx.triggered_id

    # Handle Adding
    if triggered_id == "add-freq-btn":
        if len(children) >= 5:
            return children

        new_index = str(uuid.uuid4())[:8]

        new_row = dbc.Row(
            [
                dbc.Col(
                    dbc.Input(
                        id={"type": "freq-input", "index": new_index},
                        type="number",
                        placeholder="kHz",
                        max=1000,
                    ),
                    width=8,
                ),
                dbc.Col(
                    dbc.Button(
                        "×",
                        id={"type": "remove-freq", "index": new_index},
                        color="danger",
                        outline=True,
                        size="sm",
                    ),
                    width=2,
                ),
                dbc.Col(
                    html.Div(id={"type": "freq-status", "index": new_index}), width=2
                ),
            ],
            id={"type": "freq-row", "index": new_index},
            className="mb-2",
            align="center",
        )

        children.append(new_row)
        return children

    # Handle Removing
    if isinstance(triggered_id, dict) and triggered_id.get("type") == "remove-freq":
        target_index = triggered_id.get("index")
        # Filter out the row that matches the clicked button's index
        new_children = [
            row for row in children if row["props"]["id"]["index"] != target_index
        ]
        return new_children

    return children


@app.callback(
    Output("hw-amplitude", "value"),
    Input("hw-amplitude", "value"),
    prevent_initial_call=True,
)
def update_amplitude(amp):
    if amp is None:
        return 0.5
    new_amp = min(float(amp), 1.0)
    iq.amplitude = new_amp
    return new_amp


@app.callback(
    Output("experiment-store", "data"),
    Output("mag-plot", "figure"),
    Output("phase-plot", "figure"),
    Output("active-experiment-display", "children"),
    Output("number-measurements-display", "children"),
    Input("start-btn", "n_clicks"),
    Input("measure-btn", "n_clicks"),
    State("experiment-name", "value"),
    State("experiment-store", "data"),
    State("sample-count", "value"),
    State({"type": "freq-input", "index": ALL}, "value"),
    State("diff-amp-gain-input", "value"),
    prevent_initial_call=True,
)
def handle_experiment_logic(
    start_clicks, measure_clicks, name_input, exp_data, samples, freq_list, amp_gain
):
    triggered_id = ctx.triggered_id

    print("RAW amp_gain from UI:", amp_gain, type(amp_gain))
    gain_val = float(amp_gain) if amp_gain is not None else 16000.0

    if triggered_id == "start-btn":
        current_name = name_input if name_input else "unnamed_experiment"
        return (
            {"id": str(uuid.uuid4()), "name": current_name, "measurements": []},
            go.Figure(),
            go.Figure(),
            current_name,
            "0",
        )

    elif triggered_id == "measure-btn":
        if not exp_data:
            return (
                dash.no_update,
                dash.no_update,
                dash.no_update,
                dash.no_update,
                dash.no_update,
            )

        active_freqs = [min(float(f), 1000) for f in freq_list if f is not None]
        if not active_freqs:
            return (
                dash.no_update,
                dash.no_update,
                dash.no_update,
                dash.no_update,
                dash.no_update,
            )

        measurements = list(exp_data.get("measurements", []))
        existing_batches = [m.get("batch", 0) for m in measurements]
        current_batch_index = max(existing_batches) + 1 if existing_batches else 1

        for f in active_freqs:
            mag, phase = take_measurement(freq=f, samples=samples, gain=gain_val)
            measurements.append(
                {
                    "batch": current_batch_index,
                    "frequency": f,
                    "magnitude": mag,
                    "phase": phase,
                }
            )

        new_exp_data = dict(exp_data)
        new_exp_data["measurements"] = measurements

        mag_fig = go.Figure()
        phase_fig = go.Figure()

        df = pd.DataFrame(measurements)
        if not df.empty:
            for f in df["frequency"].unique():
                df_f = df[df["frequency"] == f]
                mag_fig.add_trace(
                    go.Scatter(x=df_f["batch"], y=df_f["magnitude"], name=f"{f}kHz")
                )
                phase_fig.add_trace(
                    go.Scatter(x=df_f["batch"], y=df_f["phase"], name=f"{f}kHz")
                )

        mag_fig.update_layout(
            title="Magnitude (uV)",
            template="plotly_white",
            xaxis_title="Measurement Step",
        )
        phase_fig.update_layout(
            title="Phase (Degrees)",
            template="plotly_white",
            xaxis_title="Measurement Step",
        )

        return (
            new_exp_data,
            mag_fig,
            phase_fig,
            new_exp_data["name"],
            str(current_batch_index),
        )

    return dash.no_update


@app.callback(
    Output("download-data", "data"),
    Input("download-btn", "n_clicks"),
    State("experiment-store", "data"),
    prevent_initial_call=True,
)
def download_csv(_, exp_data):
    if exp_data is None or not exp_data.get("measurements"):
        return dash.no_update

    df = pd.DataFrame(exp_data["measurements"])

    df_wide = df.pivot(index='batch', columns='frequency', values=['magnitude', 'phase'])

    df_wide.columns = [f"{metric}_{int(freq)}kHz" for metric, freq in df_wide.columns]
    
    df_wide.reset_index(inplace=True)

    filename = f"{exp_data.get('name', 'experiment')}_wide.csv"
    return dcc.send_data_frame(df_wide.to_csv, filename, index=False)


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
    # app.run()
