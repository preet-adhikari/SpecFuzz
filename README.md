
# SpecFuzz

SpecFuzz is a Python CLI tool that takes an OpenAPI 3.x specification and automatically generates, executes, and validates happy-path and negative fuzzing test cases against a target REST API.

## Prerequisites

* **Python 3.12+**
* **Docker** running a local MongoDB instance.



## Setup & Installation

1. **Clone the repository and enter the project directory:**
   ```bash
   git clone https://github.com/preet-adhikari/SpecFuzz.git
   cd SpecFuzz
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate    # macOS/Linux
   .venv\Scripts\activate       # Windows
   ```
   Use `python3` on macOS/Linux or `python` on Windows when creating the virtual environment. Once `.venv` is activated, `python` works on all platforms.

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Start MongoDB (Docker):**
  SpecFuzz saves run results to both local JSONL files and MongoDB. Start a local MongoDB container (via Docker) before running the app or the integration/system/acceptance test suites:
    ```bash
     docker run -d --name specfuzz-mongo -p 27017:27017 mongo:latest
    ``` 

## Running the Application

Run `spec_fuzz.py` from the project root and pass the path to an OpenAPI 3.x spec file:

```bash
python spec_fuzz.py <path/to/your_spec.yaml>
```
The `servers` url in `<path/to/your_spec.yaml>` must point to a running target API.

### Common Options
* **Reproducible runs with a seed:**
  ```bash
  python spec_fuzz.py <path/to/your_spec.yaml> --seed 42
  ```
* **Generate specific report formats (`cli`, `json`, `csv`, `pdf`, or `all`):**
  ```bash
  python spec_fuzz.py <path/to/your_spec.yaml> --reports json
  ```

## Running the Test Suites

SpecFuzz uses `pytest` with four distinct test levels. All tests run offline using `tmp_path`, OS-assigned ephemeral localhost ports, and isolated test databases in MongoDB.

*Note: Unit tests run completely in-memory with mocks. Integration, System, and Acceptance tests require your local Docker/OrbStack MongoDB container to be running.*

### Run the Full Suite
```bash
pytest -v
```

### Run by Test Level
* **Unit Tests:**
  ```bash
  pytest -v tests/unit_tests
  ```
* **Integration Tests:**
  ```bash
  pytest -v tests/integration_tests
  ```
* **System Tests:**
  ```bash
  pytest -v tests/system_tests
  ```
* **Acceptance Tests:**
  ```bash
  pytest -v tests/acceptance_tests
  ```

### Run with Code Coverage
```bash
pytest --cov=. --cov-report=term-missing
```