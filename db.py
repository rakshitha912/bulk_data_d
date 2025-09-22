import mysql.connector
from mysql.connector import pooling

# MySQL connection configuration
dbconfig = {
    "host": "localhost",
    "user": "bulkuser",          # Use the user you just created
    "password": "bulk_pass",     # Use the password you set
    "database": "bulk_data_db"
}

# Create a connection pool
cnxpool = pooling.MySQLConnectionPool(
    pool_name="mypool",
    pool_size=5,
    **dbconfig
)

# Function to get a connection from the pool
def get_connection():
    return cnxpool.get_connection()
