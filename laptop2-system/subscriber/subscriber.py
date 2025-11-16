import json
import time
import psycopg2
import paho.mqtt.client as mqtt
import sys
import os

# Add the project root to the Python path to allow for absolute imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.config_loader import load_config
from utils.logger import setup_logger


# Setup logger
logger = setup_logger(__name__)

# MQTT Configuration
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_TOPIC = "powder_maker/sim/data"

# Global variable for DB connection
db_connection = None

def get_db_connection():
    """Establishes a connection to the database."""
    global db_connection
    if db_connection is None or db_connection.closed:
        try:
            # Load config relative to the project root, not the current file
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            dotenv_path = os.path.join(project_root, '.env')
            config = load_config(dotenv_path)

            db_connection = psycopg2.connect(**config)
            logger.info("Database connection established.")
        except psycopg2.OperationalError as e:
            logger.error(f"Could not connect to the database: {e}")
            db_connection = None
    return db_connection

def on_connect(client, userdata, flags, rc):
    """Callback for when the client connects to the MQTT broker."""
    if rc == 0:
        logger.info("Connected to MQTT Broker!")
        client.subscribe(MQTT_TOPIC)
    else:
        logger.error(f"Failed to connect, return code {rc}\n")

def on_disconnect(client, userdata, rc):
    """Callback for when the client disconnects from the MQTT broker."""
    logger.warning("Disconnected from MQTT Broker. Attempting to reconnect...")

def on_message(client, userdata, msg):
    """Callback for when a message is received from the MQTT broker."""
    try:
        payload = msg.payload.decode()
        data = json.loads(payload)

        # Ensure message is a dictionary and has the required keys
        if isinstance(data, dict) and all(k in data for k in ['timestamp', 'tag', 'value']):
            insert_data(data)
        else:
            logger.warning(f"Received malformed message: {payload}")

    except json.JSONDecodeError:
        logger.error(f"Could not decode JSON from message: {msg.payload.decode()}")
    except Exception as e:
        logger.error(f"An error occurred in on_message: {e}")

def insert_data(data):
    """Inserts a single data point into the TimescaleDB hypertable."""
    conn = get_db_connection()
    if conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO plc_signals (ts, tag, value) VALUES (%s, %s, %s)",
                    (data['timestamp'], data['tag'], str(data['value']))
                )
                conn.commit()
                logger.info(f"Inserted data for tag: {data['tag']}")
        except psycopg2.Error as e:
            logger.error(f"Database insertion failed: {e}")
            conn.rollback()
        except Exception as e:
            logger.error(f"An unexpected error occurred during insertion: {e}")
            conn.rollback()

def main():
    """Main function to setup and run the MQTT subscriber."""
    client = mqtt.Client(client_id="laptop2-subscriber")
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    while True:
        try:
            logger.info(f"Connecting to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}...")
            client.connect(MQTT_BROKER, MQTT_PORT, 60)
            client.loop_forever()
        except ConnectionRefusedError:
            logger.error("Connection refused. Retrying in 5 seconds...")
            time.sleep(5)
        except OSError as e:
            logger.error(f"A network error occurred: {e}. Retrying in 5 seconds...")
            time.sleep(5)
        except Exception as e:
            logger.error(f"An unexpected error occurred: {e}. Retrying in 5 seconds...")
            time.sleep(5)

if __name__ == '__main__':
    main()
