Semiconductor Wafer Analysis


A python based semiconductor wafer test analysis, with an interactive visualization tool used to identify test failures and visualize the error distribution across a semiconductor wafer.


Project Overview
This project's main goal is to automate the analysis of semiconductor wafer test logs by extracting all test results, and calculating any statistical metrics that could be used in identifying key issues and failure patterns. Generating a wafer map and an interactive dashboard helps in visualizing the spatial distribution of failures across a wafer, with the user being able to investigate individual die failures and its respective test results. Such applications can be found in semiconductor manufacturing, where extensive electrical testing is needed to evaluate the performance and reliability in each die. By analyzing a large amount of test data, engineering can better identify recurring failures and any defects.


Current Features
Data Processing
- Automated parsing of ATE array-log files
- Extraction of die coordinates, test numbers, test names, and pin information
- Extraction of measured values, and tester flags
- Identify repeated test executions
Statistical Analysis
- Individual die test pass rates
- Total passed and failed test executions
- Unique failed test identification
Wafer Visualization
- Static wafer pass/fail maps
- Failure-intensity maps
- Interactive wafer maps with hover information
Failure Analysis
- Measured values and electrical test limits
- Functional test failure diagnostics
- Identification of measurements above and below specified limits


Installations
- Clone the repository: git clone https://github.com/ThOmaSalBerT09/Semiconductor-Wafer-Analysis.git
cd Semiconductor-Wafer-Analysis
- Create a Python virtual environment: python3 -m venv .venv
- Activate virtual environment: source .venv/bin/activate
- install required dependencies: pip install -r requirements.txt


Usage
- Provide ATE array-log file: python Python_Code.py your_file.std_arraylog.txt
- Launch interactive dashboard: python wafer_dashboard.py your_file.std_arraylog.txt
- Open following web browser: http://127.0.0.1:8050/


Author Thomas Albert

