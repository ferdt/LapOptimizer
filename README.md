# 🏎️ Lap Optimizer

Lap Optimizer is a modern, web-based graphical interface built with **Streamlit** to interact with the **Fastest-Lap** optimal lap time simulation library. It allows you to visualize race tracks, edit vehicle properties, run simulations to find the optimal lap time trajectory, and compare telemetry results.

---

## 🌟 Key Features

- **📍 Tracks**: Visualize track limits, centerlines, and start/finish lines.
- **🚗 Vehicles**: View and modify aerodynamic, powertrain, and chassis specifications for F1 cars, touring cars, and karts.
- **⚡ Simulation**: Configure and execute lap time optimizations to compute the theoretical limit of a car-track combination.
- **📊 Results**: Analyze simulated speed traces, accelerations, steering inputs, and compare vehicle performance side-by-side.

---

## 🚀 How to Run (The Easy Way)

The repository includes convenient startup scripts that automate the detection of Python, creation of a clean virtual environment, installation of required dependencies, and application launch.

### Windows
Double-click `run.bat` or run it from the command line:
```cmd
run.bat
```

### macOS / Linux
Open a terminal in the project directory and run:
```bash
chmod +x run.sh
./run.sh
```

---

## 🛠️ Manual Installation & Setup

If you prefer to configure your environment manually, execute the following steps:

1. **Clone or Navigate to the Repository:**
   ```bash
   cd LapOptimizer
   ```

2. **Create a Virtual Environment:**
   ```bash
   python -m venv .venv
   ```

3. **Activate the Virtual Environment:**
   - **Windows (Command Prompt):**
     ```cmd
     .venv\Scripts\activate.bat
     ```
   - **Windows (PowerShell):**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     source .venv/bin/activate
     ```

4. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Start the Application:**
   ```bash
   streamlit run app.py
   ```

---

## ⚙️ Physics Engine Backend (Fastest-Lap)

The application operates in one of two modes depending on the availability of the `Fastest-Lap` backend library:

### 1. Mock Mode (Default out-of-the-box)
If the compiled native library (`libfastestlapc.dll` / `.dylib` / `.so`) is not found, the application automatically activates **Mock Mode**.
- In Mock Mode, you can still fully test the UI, inspect tracks, edit vehicles, and view generated physics-like mock telemetry.

### 2. Real Simulation Mode
To run real physical simulations:
1. Ensure the `Fastest-Lap` library is compiled.
2. Put the compiled binary in one of the following directories:
   - `../Fastest-Lap/bin` (relative to the `LapOptimizer` directory)
   - `../Fastest-Lap/lib`
   - Directly inside `LapOptimizer`
3. Upon startup, the app will auto-detect the library and show a green status check: `✅ Library Loaded`.

---

## 🧪 Running the Test Suite

An automated test suite is provided to verify the wrapper logic and simulated output. You can run it with:

```bash
python test_suite.py
```

This runs a matrix of simulations across multiple vehicle classes (`f1`, `touring`, `kart`) and tracks to ensure the math and simulation wrappers function perfectly.

---

## 📁 Repository Structure

```
LapOptimizer/
├── app.py                   # Main application landing page & status dashboard
├── pages/                   # Multi-page Streamlit application structure
│   ├── 1_Tracks.py          # Track configuration & visualization
│   ├── 2_Vehicles.py        # Vehicle parameter manager
│   ├── 3_Simulation.py      # Simulation runner setup
│   └── 4_Results.py         # Advanced telemetry analysis
├── utils.py                 # Core business logic and FastestLap Python wrapper
├── plot_generator.py        # Custom Matplotlib plotting tools
├── test_suite.py            # Automated tests
├── requirements.txt         # Package dependencies (Streamlit, Plotly, Pandas, etc.)
├── run.bat                  # One-click startup script for Windows
└── run.sh                   # One-click startup script for macOS/Linux
```
