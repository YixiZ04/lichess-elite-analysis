import os
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.pgn_parser import Pgn2JsonParser

from tqdm import tqdm

# Parameters

_YEARS = ("2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025")
_MONTHS = ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12")

ROOT_PATH2JSON_RAW_DATA = os.path.join(os.getcwd(), "data", "raw_data_json")

RAW_JSON_FILES = (os.path.join(ROOT_PATH2JSON_RAW_DATA, f"lichess_elite_{year}-{month}.json") for year in _YEARS for
                  month in _MONTHS)

_MISSING_DATE_FILES = (next(RAW_JSON_FILES) for _ in range(2))  # Only the first 2 files (2018-01, 2018-02)

_MISSING_DATES = ("2018.01.15", "2018.02.14")  # Random dates only to temporarily fill the data column

MISSING_DATE_DICT = {
    file: date_ for date_, file in zip(_MISSING_DATES, _MISSING_DATE_FILES)
}
ROOT_PATH2PROCESSED_DATA = os.path.join(os.getcwd(), "data", "mongo_collections")

COLLECTION = f"LichessEliteGames.json"

COLLECTION_PARQUET = f"LichessEliteGames.parquet"


# PysparkDataProcessor

class PysparkDataProcessor:
    """Processes raw .json files and the writes one file that corresponds to a MongoDB collection."""

    def __init__(self,
                 spark: SparkSession,
                 root_path2json_raw_data=ROOT_PATH2JSON_RAW_DATA,
                 raw_json_files=RAW_JSON_FILES,
                 root_path2processed_data=ROOT_PATH2PROCESSED_DATA,
                 missing_date_dict=MISSING_DATE_DICT,
                 collection=COLLECTION,
                 collection_parquet=COLLECTION_PARQUET):

        if not Path(root_path2json_raw_data).exists():
            print("The json files do not exist, building them...")
            temp_json_files_builder = Pgn2JsonParser()
            temp_json_files_builder.parse_pgn2json()

        self.raw_json_files = raw_json_files

        self.root_path2processed_data = root_path2processed_data
        os.makedirs(root_path2processed_data, exist_ok=True)

        self.spark = spark

        self.missing_date_dict = missing_date_dict

        self.collection_df = None  # Stores the final df that will be saved

        self.collection = os.path.join(self.root_path2processed_data, collection)

        self.collection_parquet = os.path.join(self.root_path2processed_data, collection_parquet)

    def _process_missing_date_files(self, path2file):
        """Processes the missing dates files."""

        self.collection_df = self.collection_df.replace("????.??.??", self.missing_date_dict[path2file], subset=["Date"])

    def _filter_by_elo(self):
        """Keep only those games of a 2300 vs 2500"""
        self.collection_df = self.collection_df.filter(
            (F.col("WhiteElo") >= 2300) & (F.col("BlackElo") >= 2500) |
            (F.col("WhiteElo") >= 2500) & (F.col("BlackElo") >= 2300)
        )

    def _add_year_month_columns(self):
        """Obtains year and month from Data column (YYYY-MM-DD), also drops it."""

        # Keep only Year and Month and Drop Dates
        print("Appending Year and Month columns. Dropping Dates...")
        self.collection_df = (self.collection_df.withColumn("Date", F.to_date("Date", "yyyy.MM.dd"))
                              .withColumn("Year", F.year("Date"))
                              .withColumn("Month", F.month("Date"))
                              .drop("Date"))

    def _fill_na_values(self):
        """Mainly in 4 columns: BlackTitle, WhiteTitle, LichessURL, Variation. Makes queries easier and less ambiguous."""

        # Fill NA
        print("Filling NA values...")
        self.collection_df = self.collection_df.fillna({
            "BlackTitle": "No Title",
            "WhiteTitle": "No Title",
            "LichessURL": "Not found",
            "Variation": "-"
        })

    def _check_if_more_na_values(self, compared_df):
        """In case of there were more NA values in other columns, those values would need to be dropped.
        Although here, this is not applicable (confirmed), so this might be redundant."""
        # Drop NULL values if applicable

        self.collection_df = self.collection_df.dropna()
        if self.collection_df.count() != compared_df.count():
            print(f"There are {compared_df.count() - self.collection_df.count()} missing rows after filling NA!")

    def _trim_blank_spaces(self):
        """In some values, blank space is found either before it of after it, this makes sure the subsequent queries is correctly done."""
        # Trim blank spaces if exists
        print("Trimming blank spaces...")
        for column in self.collection_df.columns:
            if column != "Moves":
                self.collection_df = self.collection_df.withColumn(
                    column, F.trim(column)
                )

    def _fix_data_types(self):
        """Fix the datatype of all columns."""

        # Fix column DataType
        print(f"Fixing DataTypes...")
        self.collection_df = self.collection_df.withColumns({
            "BlackElo": F.col("BlackElo").cast("int"),
            "WhiteElo": F.col("WhiteElo").cast("int"),
            "Year": F.col("Year").cast("Int"),
            "Month": F.col("Month").cast("Int"),
            "TotalMoves": F.col("TotalMoves").cast("Int"),
            "BlackTitle": F.col("BlackTitle").cast("String"),
            "WhiteTitle": F.col("WhiteTitle").cast("String"),
            "LichessURL": F.col("LichessURL").cast("String"),
            "Opening": F.col("Opening").cast("String"),
            "Variation": F.col("Variation").cast("String"),
            "TimeControl": F.col("TimeControl").cast("String"),
            "Moves": F.col("Moves").cast("array<array<String>>"),
        })

    def _export2json(self, json_file):
        """Not using the .write() method from spark, as it is harder to configure in Windows (requires building 2 executables)."""
        # Note: The native pyspark .write() method is hard to pull in Windows, thus another approach is used instead.
        print("Exporting to json...")
        count = 0

        for row in self.collection_df.toJSON().toLocalIterator():
            json_file.write(row + "\n")
            count += 1

            if count % 10000 == 0:
                print(f"Written {count} games!")

    def _process_single_df (self, path2file, json_file):
        """Main method for processing raw data."""

        if path2file in self.missing_date_dict.keys():
            self._process_missing_date_files(path2file)

        # Make a duplicated df to log processing
        compared_df = self.collection_df

        self._filter_by_elo()

        self._add_year_month_columns()

        self._fill_na_values()

        self._check_if_more_na_values(compared_df)

        self._trim_blank_spaces()

        self._fix_data_types()

        self.collection_df.show(5)

        self._export2json(json_file=json_file)

    def process_raw_data(self):
        with open(self.collection, "w", encoding="utf-8") as json_file:
            for path2file in self.raw_json_files:
                print(f"Processing: {path2file}...")
                self.collection_df = self.spark.read.json(path2file)
                self._process_single_df(path2file, json_file)
                self.collection_df = None

        print(f"Successfully processed all data!")

if __name__ == "__main__":
    pass
