"""
    This is the main script that automatize this entire ETL (Extract, Transform and Load) pipeline for Lichess elite game analysis.
    The data covers elite games from 2018-2026 on Lichess with mainly 2 filters to define what elite games are considered:
        1. 2300 vs 2500
        2. Non-bullet games.

    If you want to run the whole pipeline, it might take up to 3 days, ending up with >40 GB files.

    Two main data sources have been used:
        - Lichess Open Database (https://database.lichess.org/)
        - Lichess Elite Database from nikonoel (https://database.nikonoel.fr/)

    The filter here applied is the same as the nikonoel used for his database.

    Note: This project has no financial interests, it has been built for a coursework of the subject "NoSQL Databases" of
    Master's degree in Data Science, Big Data & Business Analytics, Ntic Masters & Universidad Complutense de Madrid.
"""


# Import modules

from src.raw_data_fetcher import RawPgnDataFetcher
from src.pgn_parser import Pgn2JsonParser
from src.spark_data_processor import PysparkDataProcessor
from src.mongo_data_loader import MongoDataLoader
from pyspark.sql import SparkSession


# main

def main():

    # Fetch raw data
    raw_data_fetcher = RawPgnDataFetcher()
    raw_data_fetcher.fetch_pgn_data()

    # Parse to json
    json_parser = Pgn2JsonParser()
    json_parser.parse_pgn2json()

    # Process json files

    # Note: if you're using WSL or a Linux distribution you can try to allocate GPU as well.
    # I am using Windows and not having time to try to configure it (neither do I know how to do so in Windows...)

    spark = (
        SparkSession.builder
        .appName("ChessAnalysis")
        .master("local[6]")                                                     # 6 cores allocated
        .config("spark.driver.memory", "6g")                                    # 6GB RAM allocated
        .config("spark.sql.shuffle.partitions", "24")
        .config("spark.sql.files.maxPartitionBytes", "64m")
        .getOrCreate()
    )

    json_processor = PysparkDataProcessor(spark)
    json_processor.process_raw_data()

    spark.stop()
    # Data Loading: Be sure you have MongoDB service activated, otherwise connection will fail.

    mongo_data_loader = MongoDataLoader()
    mongo_data_loader.load_lichess_elite_games()


if __name__ == "__main__":
    main()