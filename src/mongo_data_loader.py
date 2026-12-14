"""Loads .json files into mongoDB in localhost. It will create a database called wc_chess_analysis """


# Import modules


import os
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

import json

from pyspark.sql import SparkSession

from src.spark_data_processor import PysparkDataProcessor


# Variables

HOST = "localhost"
PORT = 27017

DB = "EliteGamesAnalysis"

COLLECTION_LICHESS_ELITE_GAMES = "LichessEliteGames"

PATH2COLLECTION = os.path.join(os.getcwd(), "data", "mongo_collections", "LichessEliteGames.json")
BATCH_SIZE = 10000

# MongoDataLoader

class MongoDataLoader:
    def __init__(self,
                 spark: SparkSession | None = None,
                 host=HOST,
                 port=PORT,
                 db=DB,
                 path2collection = PATH2COLLECTION,
                 collection_lichess_elite_games=COLLECTION_LICHESS_ELITE_GAMES,
                 batch_size=BATCH_SIZE):


        if not Path(path2collection).exists():
            print(f"{path2collection} does not exist... Need to process the raw data...")
            if spark is not None:
                print("Processing data...")
                data_processor = PysparkDataProcessor(spark=spark)
                data_processor.process_raw_data()

            else:
                raise RuntimeError("Need SparkSession to process data...")

        try:
            self.mongo_client = MongoClient(host=host,
                                            port=port,
                                            serverSelectionTimeoutMS=5000)
            self.mongo_client.admin.command("ping")

            print("Successfully connected to MongoDB")

        except ConnectionFailure as e:
            print(e)

        self.db = self.mongo_client[db]

        self.batch_size = batch_size
        self.collection = self.db[collection_lichess_elite_games]

        self.path2collection = path2collection



    def _insert_batch(self, batch):
        result = self.collection.insert_many(batch, ordered=False)
        return len(result.inserted_ids)

    def load_lichess_elite_games(self):

        max_workers = 4
        game_counter = 0
        batch = []
        futures = set()

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            with open(self.path2collection, "r", encoding="utf-8") as jsonl:
                for line in jsonl:
                    batch.append(json.loads(line))

                    if len(batch) >= self.batch_size:
                        futures.add(
                            executor.submit(self._insert_batch, batch)
                        )
                        batch = []
                        if len(futures) >= max_workers * 2:
                            done, futures = wait(
                                futures,
                                return_when=FIRST_COMPLETED
                            )
                            for future in done:
                                game_counter += future.result()
                            print(f"Loaded {game_counter:,} games...")
                if batch:
                    futures.add(
                        executor.submit(self._insert_batch, batch)
                    )

            for future in futures:
                game_counter += future.result()

        print(f"Successfully loaded {game_counter:,} games!")

        self.mongo_client.close()


if __name__ == "__main__":
    pass