from argparse import ArgumentParser
from csv import reader as csvreader
from os import listdir, walk, makedirs
from os.path import isfile, join, basename
from shutil import rmtree
from csv import writer as csvwriter
from csv import QUOTE_MINIMAL
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.patches import Patch

def get_exclusions(args):
    """Read test names to exclude. Return an empty set if the file is absent."""
    exclusions = set()

    try:
        with open(args.exclude, "r") as exclusion_file:
            for line in exclusion_file:
                test_name = line.strip()

                if test_name and not test_name.startswith("#"):
                    exclusions.add(test_name)

    except FileNotFoundError:
        print(
            f"Warning: exclusion file '{args.exclude}' was not found. "
            "No tests will be excluded."
        )

    return exclusions


def dump_dies(db, output_directory, no_sort=False, test_list=None):
    """
    Create a test summary CSV and return:
    {test_id: [number_passed, number_run, total_duration]}
    """
    makedirs(output_directory, exist_ok=True)

    test_summary = {}

    for die_data in db.values():
        for test_type_data in die_data.values():
            for test_id, records in test_type_data.items():
                if test_id not in test_summary:
                    test_summary[test_id] = [0, 0, 0]

                for record in records:
                    if record["result"]:
                        test_summary[test_id][0] += 1

                    test_summary[test_id][1] += 1
                    test_summary[test_id][2] += record.get("duration", 0)

    # Include tests that were defined but never executed
    if test_list is not None:
        for test_id in test_list:
            test_summary.setdefault(test_id, [0, 0, 0])

    rows = list(test_summary.items())

    if not no_sort:
        rows.sort(key=lambda row: row[0])

    output_file = join(output_directory, "test_summary.csv")

    with open(output_file, "w", newline="") as csvfile:
        writer = csvwriter(
            csvfile,
            quoting=QUOTE_MINIMAL,
        )

        writer.writerow([
            "test_id",
            "passed",
            "total_run",
            "failed",
            "pass_rate_percent",
            "duration",
        ])

        for test_id, summary in rows:
            passed, total, duration = summary
            failed = total - passed
            pass_rate = 100 * passed / total if total else 0

            writer.writerow([
                test_id,
                passed,
                total,
                failed,
                f"{pass_rate:.2f}",
                duration,
            ])

    print(f"Created {output_file}")

    return test_summary

def create_die_summary(db, die_info, output_directory):
    """Create one summary row for each die."""
    makedirs(output_directory, exist_ok=True)

    output_file = join(output_directory, "die_summary.csv")

    with open(output_file, "w", newline="") as csvfile:
        writer = csvwriter(csvfile, quoting=QUOTE_MINIMAL)

        writer.writerow([
            "x",
            "y",
            "head_site",
            "hard_bin",
            "soft_bin",
            "tests_run",
            "tests_passed",
            "tests_failed",
            "status",
            "failed_tests",
            "source_file",
        ])

        # Sort first by X coordinate and then by Y coordinate
        for die in sorted(die_info):
            info = die_info[die]

            tests_run = 0
            tests_passed = 0
            failed_tests = set()

            # A die might not appear in db if all its tests were excluded
            die_results = db.get(die, {})

            for test_type_data in die_results.values():
                for test_id, records in test_type_data.items():
                    for record in records:
                        tests_run += 1

                        if record["result"]:
                            tests_passed += 1
                        else:
                            failed_tests.add(test_id)

            tests_failed = tests_run - tests_passed

            # This describes test flags, not production hard-bin status
            status = "PASS" if tests_failed == 0 else "FAIL"

            writer.writerow([
                info["x"],
                info["y"],
                info["head_site"],
                info["hard_bin"],
                info["soft_bin"],
                tests_run,
                tests_passed,
                tests_failed,
                status,
                ";".join(sorted(failed_tests)),
                info["source_file"],
            ])

    print(f"Created {output_file}")

def create_wafer_map(db, die_info, output_directory):
    """Create a PNG wafer map showing the status of every die."""
    makedirs(output_directory, exist_ok=True)

    x_coordinates = []
    y_coordinates = []
    colors = []

    for die in sorted(die_info):
        x, y = die
        die_failed = False

        die_results = db.get(die, {})

        for test_type_data in die_results.values():
            for records in test_type_data.values():
                for record in records:
                    if not record["result"]:
                        die_failed = True
                        break

                if die_failed:
                    break

            if die_failed:
                break

        x_coordinates.append(x)
        y_coordinates.append(y)

        if die_failed:
            colors.append("red")
        else:
            colors.append("green")

    figure, axes = plt.subplots(figsize=(10, 8))

    axes.scatter(
        x_coordinates,
        y_coordinates,
        c=colors,
        marker="s",
        s=350,
        edgecolors="black",
        linewidths=0.6,
    )

    axes.set_title("Wafer Test Map")
    axes.set_xlabel("Die X Coordinate")
    axes.set_ylabel("Die Y Coordinate")

    # Place the lowest Y-coordinate at the top of the map
    axes.invert_yaxis()

    axes.set_aspect("equal", adjustable="box")
    axes.grid(True, linestyle="--", alpha=0.3)

    legend_items = [
        Patch(facecolor="green", edgecolor="black", label="PASS"),
        Patch(facecolor="red", edgecolor="black", label="FAIL"),
    ]

    axes.legend(handles=legend_items, title="Die Status")

    output_file = join(output_directory, "wafer_map.png")

    figure.tight_layout()
    figure.savefig(output_file, dpi=200)
    plt.close(figure)

    print(f"Created {output_file}")

def create_failure_intensity_map(db, die_info, output_directory):
    """Color each die by its number of failed test executions."""
    makedirs(output_directory, exist_ok=True)

    x_coordinates = []
    y_coordinates = []
    failure_counts = []

    for die in sorted(die_info):
        x, y = die
        failed = 0

        for test_type_data in db.get(die, {}).values():
            for records in test_type_data.values():
                for record in records:
                    if not record["result"]:
                        failed += 1

        x_coordinates.append(x)
        y_coordinates.append(y)
        failure_counts.append(failed)

    maximum_failures = max(failure_counts, default=0)
    color_scale = Normalize(
        vmin=0,
        vmax=max(maximum_failures, 1),
    )
    color_map = plt.get_cmap("Reds")

    figure, axes = plt.subplots(figsize=(10, 8))

    die_plot = axes.scatter(
        x_coordinates,
        y_coordinates,
        c=failure_counts,
        cmap=color_map,
        norm=color_scale,
        marker="s",
        s=350,
        edgecolors="black",
        linewidths=0.6,
    )

    # Display the failure count inside each die.
    for x, y, failed in zip(
        x_coordinates,
        y_coordinates,
        failure_counts,
    ):
        red, green, blue, _ = color_map(color_scale(failed))

        brightness = (
            0.299 * red
            + 0.587 * green
            + 0.114 * blue
        )

        text_color = (
            "black" if brightness > 0.55 else "white"
        )

        axes.text(
            x,
            y,
            str(failed),
            ha="center",
            va="center",
            color=text_color,
            fontsize=7,
            fontweight="bold",
        )

    axes.set_title("Wafer Failure-Intensity Map")
    axes.set_xlabel("Die X Coordinate")
    axes.set_ylabel("Die Y Coordinate")
    axes.invert_yaxis()
    axes.set_aspect("equal", adjustable="box")
    axes.grid(True, linestyle="--", alpha=0.3)

    color_bar = figure.colorbar(die_plot, ax=axes)
    color_bar.set_label("Failed Test Executions per Die")

    output_file = join(
        output_directory,
        "failure_intensity_map.png",
    )

    figure.tight_layout()
    figure.savefig(output_file, dpi=200)
    plt.close(figure)

    print(f"Created {output_file}")

def is_wafer(name):
    return name.lower().endswith((
        ".stdf_arraylog.csv",
        ".std_arraylog.csv",
        ".stdf_arraylog.txt",
        ".std_arraylog.txt",
        ".stdf.arraylog.csv",
        ".std.arraylog.csv",
        ".stdf.arraylog.txt",
        ".std.arraylog.txt",
    ))


is_pkg = lambda name: name.startswith("Pkg") and name.endswith(".csv")
is_valid = lambda name: is_wafer(name) or is_pkg(name)

def nonblank_rows(reader):
    """Yield only CSV rows that contain at least one nonblank value."""
    for row in reader:
        if row and any(value.strip() for value in row):
            yield row


def get_log_files(args):
    # Get all log files on current directory
    pwd = "." if len(args.log) == 1 else args.log[1]
    if args.log[0] == "ALL":
        return [f for f in listdir(pwd) if isfile(f) and is_valid(f)]
    # Get all log files on current directory and subdirectories
    if args.log[0] == "RECURSIVE":
        return [join(path, name) for path, subdirs, files in walk(pwd) for name in files if is_valid(name)]
    return args.log


def parse_test_name(name) -> str:
    parts = name.strip(":").split(":")
    if len(parts) > 1 and parts[1]:
        return f"{parts[0]}:{parts[1]}"
    return parts[0]


def get_type(filename):
    """Determine the log type without depending on underscore separators."""
    name = basename(filename).lower()

    if name.startswith("pkg"):
        return "pkg"
    if ".stdf_arraylog." in name or ".stdf.arraylog." in name:
        return "stdf"
    if ".std_arraylog." in name or ".std.arraylog." in name:
        return "std"

    return "unknown"

def get_field(row, index):
    """Safely retrieve and clean a field from a CSV row."""
    if index >= len(row):
        return ""
    return row[index].strip().strip(":")


def to_number(value):
    """Convert a measurement or limit to a number when possible."""
    if value == "":
        return None

    try:
        return float(value)
    except ValueError:
        return value

def parse_files(log_files, exclusions):
    db = {}
    die_info = {}
    all_tests = set()

    for log_file in log_files:
        print(f"Parsing {log_file}...")
        test_type = get_type(log_file)

        with open(log_file, newline="") as csvfile:
            raw_reader = csvreader(
                csvfile,
                delimiter=",",
                quotechar="|",
            )
            reader = nonblank_rows(raw_reader)

            # Read the four nonblank header rows
            header = [next(reader) for _ in range(4)]

            test_definitions = []

            # Each test occupies two columns: Flags and Data
            for flag_column in range(5, len(header[3]), 2):
                data_column = flag_column + 1

                test_number = get_field(header[0], flag_column)
                pin_name = get_field(header[0], data_column)

                test_name = parse_test_name(
                    get_field(header[1], flag_column)
                )
                unit = get_field(header[1], data_column)

                low_limit = to_number(
                    get_field(header[2], flag_column)
                )
                high_limit = to_number(
                    get_field(header[2], data_column)
                )

                # Ignore completely empty test columns
                if not test_number and not test_name and not pin_name:
                    continue

                # Prevent tests with the same name from being combined
                test_id = f"{test_number}|{test_name}|{pin_name}"

                test_definitions.append({
                    "test_id": test_id,
                    "test_number": test_number,
                    "test_name": test_name,
                    "pin": pin_name,
                    "unit": unit,
                    "low_limit": low_limit,
                    "high_limit": high_limit,
                    "flag_column": flag_column,
                    "data_column": data_column,
                })

                all_tests.add(test_id)

            for line in reader:
                if len(line) < 5:
                    continue

                try:
                    die = (
                        int(get_field(line, 0)),
                        int(get_field(line, 1)),
                    )
                except ValueError:
                    print(f"Skipping invalid die row: {line[:5]}")
                    continue

                # Store information that belongs to the die
                die_info[die] = {
                    "x": die[0],
                    "y": die[1],
                    "head_site": get_field(line, 2),
                    "hard_bin": get_field(line, 3),
                    "soft_bin": get_field(line, 4),
                    "source_file": log_file,
                }

                for test in test_definitions:
                    flag = get_field(line, test["flag_column"])
                    measured_value = to_number(
                        get_field(line, test["data_column"])
                    )

                    # Test was not run or no result was recorded
                    if flag == "":
                        continue

                    if (
                        test["test_name"] in exclusions
                        or test["test_id"] in exclusions
                    ):
                        continue

                    result_record = {
                        # Keep these fields for dump_dies()
                        "name": test["test_id"],
                        "result": flag == "P",
                        "duration": 0,

                        # New information for maps and statistics
                        "test_number": test["test_number"],
                        "test_name": test["test_name"],
                        "pin": test["pin"],
                        "unit": test["unit"],
                        "low_limit": test["low_limit"],
                        "high_limit": test["high_limit"],
                        "value": measured_value,
                        "flag": flag,
                    }

                    db.setdefault(die, {}) \
                      .setdefault(test_type, {}) \
                      .setdefault(test["test_id"], []) \
                      .append(result_record)

    return db, all_tests, die_info

if __name__ == "__main__":

    # Parse command line arguments
    parser = ArgumentParser()
    parser.add_argument("log", nargs="+", type=str, help="Input ATE log. Can be ALL to search for all files starting with scq in the current directory. Can be RECURSIVE to search for all files starting with scq on the current directory and any sub-directory")
    parser.add_argument("-e", "--exclude", type=str, default="stdf.exclude", help="Exclusion file with the list of test to ignore when generating the output files")
    parser.add_argument("-n", "--no_sort", action="store_true", help="Prevent sorting of the tests and dies in the output files")
    args = parser.parse_args()

    # Parse the list of input files and exclusions
    log_files = get_log_files(args)
    exclusions = get_exclusions(args)

    # Global dictionary to save test status across dies
    db, tests, die_info = parse_files(log_files, exclusions)

    # Print total number of tests and dies found
    total_dies = len(db)
    total_tests = len({test for die in db for ttype in db[die] for test in db[die][ttype]})
    print(f"Found {total_tests} tests across {total_dies} dies")

    # Exit early if no test was processed
    if not total_tests: exit(2)

    # Generate the summary files and aglomerate test data
    rmtree("output", ignore_errors=True)

    test_summary = dump_dies(
        db,
        "output",
        args.no_sort,
        test_list=tests,
    )      

    create_die_summary(db, die_info, "output")
    create_wafer_map(db, die_info, "output")
    create_failure_intensity_map(db, die_info, "output")

    # Calculate the total number of test runs and how many passed
    passed, total, duration = [sum(row) for row in zip(*list(test_summary.values()))]

    # Print the final status
    print(f"Total passed / Total run = {passed}/{total} ({100 * passed / total if total else 0:.2f}%)")

    # Exit indicating if there were errors
    exit(1 if passed != total else 0)