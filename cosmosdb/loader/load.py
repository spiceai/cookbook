"""Write JSON files to containers of the `store` database: load.py <container>=<file> ..."""

import json
import sys
import time

from azure.core.exceptions import AzureError
from azure.cosmos import CosmosClient, PartitionKey

ENDPOINT = "http://localhost:8081/"
# The key that every Azure Cosmos DB emulator uses. It is published by Microsoft and is not a secret.
KEY = "C2y6yDjf5/R+ob0N8A7Cgv30VRDJIWEHLM+4QDU5DE2nQ9nDuVTqobD4b8mGGyPMbIZnqyMsEcaGQy67XIw/Jw=="
PARTITION_KEYS = {"products": "/id", "orders": "/customer"}


def open_database():
    # The emulator can accept connections shortly before it can create a database.
    for attempt in range(30):
        try:
            return CosmosClient(ENDPOINT, KEY).create_database_if_not_exists("store")
        except AzureError:
            if attempt == 29:
                raise
            time.sleep(2)


database = open_database()
for argument in sys.argv[1:]:
    name, file = argument.split("=", 1)
    container = database.create_container_if_not_exists(name, PartitionKey(PARTITION_KEYS[name]))
    with open(f"/data/{file}", encoding="utf-8") as source:
        documents = json.load(source)
    for document in documents:
        container.upsert_item(document)
    print(f"Wrote {len(documents)} documents to store.{name}")
