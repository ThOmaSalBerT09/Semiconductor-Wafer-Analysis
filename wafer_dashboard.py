from math import log1p
from sys import argv

from dash import Dash, Input, Output, dash_table, dcc, html
import plotly.graph_objects as go

from Python_Code import parse_files


if len(argv) != 2:
    print("Usage: python wafer_dashboard.py <array-log filename>")
    exit(2)


# Load the wafer data.
log_file = argv[1]

db, tests, die_info = parse_files(
    [log_file],
    exclusions=set(),
)


x_coordinates = []
y_coordinates = []
failure_counts = []
hover_information = []


for die in sorted(die_info):
    x, y = die

    tests_run = 0
    tests_passed = 0
    tests_failed = 0
    unique_failed_tests = set()

    for test_type_data in db.get(die, {}).values():
        for test_id, records in test_type_data.items():
            for record in records:
                tests_run += 1

                if record["result"]:
                    tests_passed += 1
                else:
                    tests_failed += 1
                    unique_failed_tests.add(test_id)

    pass_rate = (
        100 * tests_passed / tests_run
        if tests_run
        else 0
    )

    info = die_info[die]

    x_coordinates.append(x)
    y_coordinates.append(y)
    failure_counts.append(tests_failed)

    hover_information.append(
        f"<b>Die ({x}, {y})</b><br>"
        f"Tests run: {tests_run}<br>"
        f"Passed: {tests_passed}<br>"
        f"Failed executions: {tests_failed}<br>"
        f"Unique failed tests: {len(unique_failed_tests)}<br>"
        f"Pass rate: {pass_rate:.2f}%<br>"
        f"Hard bin: {info.get('hard_bin', 'N/A')}<br>"
        f"Soft bin: {info.get('soft_bin', 'N/A')}"
    )


# A logarithmic scale prevents the 760-failure die from
# making all other failing dies appear white.
color_values = [
    log1p(count)
    for count in failure_counts
]


wafer_figure = go.Figure(
    data=[
        go.Scatter(
            x=x_coordinates,
            y=y_coordinates,
            customdata=list(zip(x_coordinates, y_coordinates)),
            mode="markers",
            marker={
                "symbol": "square",
                "size": 32,
                "color": color_values,
                "colorscale": "Reds",
                "cmin": 0,
                "cmax": max(color_values, default=1),
                "line": {
                    "color": "black",
                    "width": 1,
                },
                "colorbar": {
                    "title": "Failure intensity<br>(log scale)",
                },
            },
            text=hover_information,
            hovertemplate="%{text}<extra></extra>",
        )
    ]
)


wafer_figure.update_layout(
    title="Interactive Wafer Failure Map",
    xaxis_title="Die X Coordinate",
    yaxis_title="Die Y Coordinate",
    template="plotly_white",
    height=800,
    width=1000,
    hovermode="closest",
)


wafer_figure.update_xaxes(
    dtick=1,
    showgrid=True,
)


wafer_figure.update_yaxes(
    dtick=1,
    showgrid=True,
    autorange="reversed",
    scaleanchor="x",
    scaleratio=1,
)


app = Dash(__name__)


app.layout = html.Div(
    children=[
        html.H1(
            "Wafer Test Dashboard",
            style={"textAlign": "center"},
        ),

        html.P(
            f"Loaded {len(die_info)} dies and "
            f"{len(tests)} tests.",
            style={"textAlign": "center"},
        ),

        dcc.Graph(
            id="wafer-map",
            figure=wafer_figure,
        ),

        html.Div(
            id="die-details",
            children="Click a die to view its test results.",
            style={
            "maxWidth": "1000px",
            "margin": "20px auto",
            "padding": "20px",
            "border": "1px solid #cccccc",
            "borderRadius": "8px",
            "backgroundColor": "#f8f8f8",
            },
        ),
    ]
)
def format_value(value):
    """Format measurements and limits for the table."""
    if value is None or value == "":
        return "N/A"

    if isinstance(value, float):
        return f"{value:g}"

    return str(value)


def is_functional_record(record):
    """Return True when the record contains functional-test diagnostics."""
    unit = str(record.get("unit") or "").strip().upper()

    return unit == "1STFAILADRS"


def explain_failure(record):
    """Explain a failure according to its record type."""
    flag = record.get("flag", "F")

    if is_functional_record(record):
        address = format_value(record.get("value"))

        return (
            f"Functional test failed; "
            f"first failure address: {address}; "
            f"tester flag: {flag}"
        )

    value = record.get("value")
    low_limit = record.get("low_limit")
    high_limit = record.get("high_limit")
    unit = record.get("unit") or ""

    numeric_types = (int, float)

    if (
        isinstance(value, numeric_types)
        and isinstance(low_limit, numeric_types)
        and value < low_limit
    ):
        difference = low_limit - value
        return f"{difference:g} {unit} below lower limit".strip()

    if (
        isinstance(value, numeric_types)
        and isinstance(high_limit, numeric_types)
        and value > high_limit
    ):
        difference = value - high_limit
        return f"{difference:g} {unit} above upper limit".strip()

    if isinstance(value, numeric_types):
        return (
            f"Tester flag: {flag}; "
            "value is within the listed numerical limits"
        )

    return f"Tester marked failure; tester flag: {flag}"



@app.callback(
    Output("die-details", "children"),
    Input("wafer-map", "clickData"),
)
def display_die_details(click_data):
    if click_data is None:
        return "Click a die to view its test results."

    x, y = click_data["points"][0]["customdata"]
    die = (int(x), int(y))

    tests_run = 0
    tests_passed = 0
    failed_tests = {}

    for test_type, test_type_data in db.get(die, {}).items():
        for test_id, records in test_type_data.items():
            for record in records:
                tests_run += 1

                if record["result"]:
                    tests_passed += 1
                    continue

                # Group repeated failures of the same test together.
                key = (test_type, test_id)

                if key not in failed_tests:
                    failed_tests[key] = {
                        "test_number": record.get(
                            "test_number", "N/A"
                        ),
                        "test_name": record.get(
                            "test_name", "N/A"
                        ),
                        "pin": record.get("pin", "N/A"),
                        "test_type": test_type.upper(),
                        "values": [],
                        "low_limit": format_value(
                            record.get("low_limit")
                        ),
                        "high_limit": format_value(
                            record.get("high_limit")
                        ),
                        "unit": record.get("unit") or "N/A",
                        "failure_reasons": set(),
                        "failures": 0,
                    }

                failed_tests[key]["failures"] += 1

                failed_tests[key]["values"].append(
                    format_value(record.get("value"))
                )

                failed_tests[key]["failure_reasons"].add(
                    explain_failure(record)
                )

    tests_failed = tests_run - tests_passed

    pass_rate = (
        100 * tests_passed / tests_run
        if tests_run
        else 0
    )

    info = die_info.get(die, {})

    failed_test_rows = []

    for test_data in failed_tests.values():
        # Remove duplicate measured values while preserving order.
        unique_values = list(dict.fromkeys(test_data["values"]))

        if len(unique_values) <= 3:
            value_display = ", ".join(unique_values)
        else:
            value_display = (
                ", ".join(unique_values[:3])
                + f" (+{len(unique_values) - 3} more)"
            )

        failed_test_rows.append({
            "test_number": test_data["test_number"],
            "test_name": test_data["test_name"],
            "pin": test_data["pin"],
            "test_type": test_data["test_type"],
            "value": value_display,
            "low_limit": test_data["low_limit"],
            "high_limit": test_data["high_limit"],
            "unit": test_data["unit"],
            "failure_reason": "; ".join(
                sorted(test_data["failure_reasons"])
            ),
            "failures": test_data["failures"],
        })

    failed_test_rows.sort(
        key=lambda row: (
            -row["failures"],
            str(row["test_number"]),
            str(row["pin"]),
        )
    )

    if failed_test_rows:
        failed_test_table = dash_table.DataTable(
            columns=[
                {"name": "Test Number", "id": "test_number"},
                {"name": "Test Name", "id": "test_name"},
                {"name": "Pin", "id": "pin"},
                {"name": "Type", "id": "test_type"},
                {"name": "Measured Value", "id": "value"},
                {"name": "Low Limit", "id": "low_limit"},
                {"name": "High Limit", "id": "high_limit"},
                {"name": "Unit", "id": "unit"},
                {"name": "Failure Reason", "id": "failure_reason"},
                {
                    "name": "Failed Executions",
                    "id": "failures",
                    "type": "numeric",
                },
            ],
            data=failed_test_rows,
            sort_action="native",
            filter_action="native",
            page_size=15,
            fixed_rows={"headers": True},
            style_table={
                "overflowX": "auto",
                "overflowY": "auto",
                "maxHeight": "600px",
                "marginTop": "15px",
            },
            style_cell={
                "textAlign": "left",
                "padding": "8px",
                "minWidth": "110px",
                "maxWidth": "260px",
                "whiteSpace": "normal",
            },
            style_header={
                "fontWeight": "bold",
                "backgroundColor": "#e8e8e8",
            },
            style_data_conditional=[
                {
                    "if": {
                        "filter_query":
                            "{failure_reason} contains \"below\""
                    },
                    "backgroundColor": "#fff0f0",
                },
                {
                    "if": {
                        "filter_query":
                            "{failure_reason} contains \"above\""
                    },
                    "backgroundColor": "#fff0f0",
                },
            ],
        )
    else:
        failed_test_table = html.P(
            "This die has no failed test executions."
        )

    return [
        html.H2(f"Selected Die: ({x}, {y})"),

        html.Ul([
            html.Li(f"Tests run: {tests_run}"),
            html.Li(f"Passed executions: {tests_passed}"),
            html.Li(f"Failed executions: {tests_failed}"),
            html.Li(
                f"Unique failed tests: {len(failed_tests)}"
            ),
            html.Li(f"Pass rate: {pass_rate:.2f}%"),
            html.Li(
                f"Hard bin: {info.get('hard_bin', 'N/A')}"
            ),
            html.Li(
                f"Soft bin: {info.get('soft_bin', 'N/A')}"
            ),
        ]),

        html.H3("Detailed Failed Tests"),
        failed_test_table,
    ]


if __name__ == "__main__":
    app.run(debug=True)