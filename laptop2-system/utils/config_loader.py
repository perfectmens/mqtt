import os
from dotenv import load_dotenv

def load_config(dotenv_path=None):
    """Loads the database configuration from a .env file."""
    if dotenv_path:
        load_dotenv(dotenv_path)
    else:
        load_dotenv()

    config = {
        "dbname": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "host": os.getenv("DB_HOST"),
        "port": os.getenv("DB_PORT")
    }
    return config

if __name__ == '__main__':
    # For testing purposes
    # To test this script directly, you might need to adjust the path
    # Example:
    # project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # dotenv_path = os.path.join(project_root, '.env')
    # config = load_config(dotenv_path)

    config = load_config()
    print("Loaded database configuration:")
    for key, value in config.items():
        print(f"  {key}: {value}")
