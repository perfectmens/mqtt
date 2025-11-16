# Laptop-2: MQTT to TimescaleDB and Real-Time Dashboard

This project is a complete, production-ready system for receiving MQTT data from a PLC, storing it in a TimescaleDB database, and visualizing it on a real-time web dashboard. It is designed for 24/7 operation and includes robust error handling and automatic reconnection features.

## System Architecture

The system is composed of three main, independently runnable components:

1.  **MQTT Subscriber (`subscriber/subscriber.py`)**: A Python service that connects to an MQTT broker, subscribes to a specific topic, and inserts every incoming message into the TimescaleDB database. It's designed to be resilient, with automatic reconnection to both the MQTT broker and the database.

2.  **Backend API (`backend/app.py`)**: A FastAPI application that provides a RESTful API to query the stored PLC data. It also includes a WebSocket endpoint to broadcast the latest data in real-time to any connected clients, such as the dashboard.

3.  **Real-Time Dashboard (`dashboard/dashboard.py`)**: A Plotly Dash web application that provides a user-friendly interface for visualizing the PLC data. It connects to the backend's WebSocket for live updates and presents the data in a clean, tabbed layout with a dark industrial theme.

## Project Structure

```
/laptop2-system
├── .env                  # Database credentials and other secrets
├── README.md             # This file
├── requirements.txt      # All Python dependencies
├── subscriber/
│   └── subscriber.py     # The MQTT data ingestion service
├── database/
│   └── schema.sql        # SQL script for creating the database table
├── backend/
│   └── app.py            # The FastAPI backend API
├── dashboard/
│   └── dashboard.py      # The Plotly Dash real-time dashboard
└── utils/
    ├── config_loader.py  # Utility to load environment variables
    └── logger.py         # Standardized logging setup
```

## Setup and Installation

### Prerequisites

*   Python 3.7+
*   PostgreSQL server with the TimescaleDB extension enabled.

### 1. Clone the Repository

Clone this project to your local machine.

### 2. Create the Database

Ensure your PostgreSQL server is running. Create a new database with the name specified in the `.env` file (default is `jaggry`).

```sql
CREATE DATABASE jaggry;
```

Connect to the new database and enable the TimescaleDB extension:

```sql
\c jaggry
CREATE EXTENSION IF NOT EXISTS timescaledb;
```

### 3. Configure Environment Variables

The `.env` file contains the connection details for your database. Copy the example below and fill in your actual credentials.

```
DB_NAME=jaggry
DB_USER=postgres
DB_PASSWORD=******
DB_HOST=localhost
DB_PORT=5439
```

### 4. Install Dependencies

Install all the required Python packages using `pip`:

```bash
pip install -r requirements.txt
```

### 5. Create the Database Table

Run the `schema.sql` script to create the `plc_signals` hypertable. You can do this using `psql`:

```bash
psql -d jaggry -U postgres -f database/schema.sql
```

## How to Run the System

You must run the three main components in separate terminals.

### Terminal 1: Run the MQTT Subscriber

This service will start listening for MQTT messages and inserting them into the database.

```bash
python subscriber/subscriber.py
```

### Terminal 2: Run the Backend API

This will start the FastAPI server, typically on `http://127.0.0.1:8000`.

```bash
python backend/app.py
```

### Terminal 3: Run the Dashboard

This will launch the Plotly Dash dashboard, which will be accessible in your web browser, usually at `http://127.0.0.1:8050`.

```bash
python dashboard/dashboard.py
```

Once all three components are running, you can open your web browser to the dashboard's URL and see the live data as it arrives.

## Long-Term Stability

*   **MQTT Subscriber**: The subscriber has a built-in reconnection loop. If the connection to the MQTT broker is lost, it will automatically try to reconnect every 5 seconds.
*   **Database Connections**: Both the subscriber and the backend API use connection pooling and robust error handling to manage database connections efficiently and recover from temporary database outages.
*   **Logging**: All components use a standardized logger. Check the console output for each service to monitor its status and diagnose any issues.
