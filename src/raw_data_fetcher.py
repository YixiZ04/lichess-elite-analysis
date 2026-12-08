"""
Fetch the raw data from both lichess elite database and lichess open database.
In some file of the elite database,
there are some problems with opening notations, thus in those cases, they will be re-build using the original open database for more accuracy.
"""

# Import modules

import requests
import zstandard as zstd
import io

import os

from pathlib import Path
from zipfile import ZipFile, BadZipFile

import chess.pgn as pgn
import pandas as pd

from concurrent.futures import ProcessPoolExecutor


# Parameters

_SEED_URL = "https://database.nikonoel.fr/lichess_elite_"
_YEARS = ("2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025")
_MONTHS = ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12")

URLS2RAW_DATA = ( f"{_SEED_URL}{year}-{month}.zip" for year in _YEARS for month in _MONTHS )

_SEED_URL2LICHESS_DB = "https://database.lichess.org/standard/lichess_db_standard_rated_"
URLS2LICHESS_DB = ( f"{_SEED_URL2LICHESS_DB}{year}-{month}.pgn.zst" for year in _YEARS for month in _MONTHS )

## The filter is 2500 vs 2300
ALLOWED_ELO = 2300  # If one player has >= 2300 it's ok
MIN_ELO = 2500      # Only if the other player had >= 2500

MIN_TIME = 180      # Minimum time control (Exclude bullet games)

# PATH2SAVE_FILES = os.path.join(os.getcwd(), "data", "raw_data")
PATH2SAVE_FILES = os.path.join(os.getcwd(), "data", "raw_data")

RAW_FILES = (f"lichess_elite_{year}-{month}.pgn" for year in _YEARS for month in _MONTHS )

PATH2SAVE_ZST_FILES = os.path.join(os.getcwd(), "data", "zst_files")

EMPTY_OPENING_THRESHOLD = 0.3

MAX_WORKERS = 4

PATH2LOGGING = os.path.join(os.getcwd(), "logs", "raw_data")

# Modify the GameBuilder to include the filter

class FilteredGameBuilder(pgn.GameBuilder):
    """This object helps to filter the games more efficiently as those games that does not satisfy the filter criteria do not have the move read nor parsed."""
    def __init__(self, game_filter):
        super().__init__()
        self.game_filter = game_filter
        self.accepted = False


    def end_headers(self):
        self.accepted = self.game_filter(self.game)

        if not self.accepted:
            return pgn.SKIP


    def result(self):
        return super().result() if self.accepted else False


# RawPngDataFetcher

class RawPgnDataFetcher:
    """Fetches the .pgn files from a given files of URLs, by defect used the one that Lichess provides."""
    def __init__(self,
                 urls2raw_data = URLS2RAW_DATA,
                 urls2lichess_db = URLS2LICHESS_DB,
                 allowed_elo = ALLOWED_ELO,
                 min_elo = MIN_ELO,
                 min_time = MIN_TIME,
                 path2save_files=PATH2SAVE_FILES,
                 raw_files = RAW_FILES,
                 path2save_zst_files = PATH2SAVE_ZST_FILES,
                 empty_opening_threshold = EMPTY_OPENING_THRESHOLD,
                 max_workers = MAX_WORKERS,
                 path2logging = PATH2LOGGING):

        self.elite_db_urls = list(urls2raw_data)

        self.urls2lichess_db = list(urls2lichess_db)

        self.allowed_elo = allowed_elo
        self.min_elo = min_elo

        self.min_time = min_time

        self.path2save_files = path2save_files
        os.makedirs(self.path2save_files, exist_ok=True)

        self.raw_files = list(raw_files)
        self.path2raw_files = list( os.path.join(self.path2save_files, pgn_filename) for pgn_filename in self.raw_files )

        self.path2save_zst_files = path2save_zst_files
        os.makedirs(self.path2save_zst_files, exist_ok=True)

        self.empty_opening_threshold = empty_opening_threshold

        self._need_rebuild_urls = []
        self._path2rebuild_files = []

        self.max_workers = max_workers

        self.path2logging = path2logging
        os.makedirs(self.path2logging, exist_ok=True)

        self.log_filename = os.path.join(self.path2logging, "missing_opening.tsv")

        self._empty_opening_count = 0
        self._total_games = 0

        self._logging_dict = {
            "filename":[],
            "missing_openings_count":[],
            "total_games": []
        }

    @staticmethod
    def _convert_raw_time_control(raw_time_control_string):
        """
            The time control that comes with the pgn files are annotated as starting_time+increment
            And for classifying a game, it has to be converted into a single number, and in case of Lichess, that number is calculated as:
                                        starting_time + 40*increment
        """

        if len(raw_time_control_string) == 0 or raw_time_control_string[0] == "-":
            return -1

        time_control = raw_time_control_string.split("+")
        starting_time = int(time_control[0])
        increment = int(time_control[1])

        return starting_time + 40*increment


    def _passed_game_filter(self, game: pgn.Game) -> bool:
        """
            This filter is built using 2 dimensions: time_control and elo as the original database has been built on both of these:
                - Excluding bullet games (time control < 180s)
                - Excluding those games that are not 2500 vs 2300
            If one of these criteria is not met, the game must be excluded.
        """

        white_elo = int(game.headers.get("WhiteElo", 0))
        black_elo = int(game.headers.get("BlackElo", 0))
        raw_time_control_string = game.headers.get("TimeControl", "")
        time_control = self._convert_raw_time_control(raw_time_control_string)

        if time_control < self.min_time:
            return False

        if not(white_elo >= self.allowed_elo and black_elo >= self.min_elo or white_elo >= self.min_elo and black_elo >= self.allowed_elo):
            return False

        return True


    @staticmethod
    def _export_clean_pgn(game: pgn.Game,
                          output):
        """Eliminates {clk} notation from the games"""

        pgn_exporter = pgn.StringExporter(comments=False,
                                          variations=False,
                                          columns=80)

        clean_pgn = game.accept(pgn_exporter)

        print(clean_pgn, file=output, end="\n\n")


    def _fetch_individual_pgn_from_lichess_db(self, url2file, path2pgn_file) -> None:
        """Fetches data from lichess standard database if needed. Here, the url is one that connects to the .pgn.zst file of lichess db."""

        fetched_games = 0

        print(f"Fetching {url2file} ...")
        with requests.get(url2file, stream=True) as response:
            response.raise_for_status()

            dctx = zstd.ZstdDecompressor()

            with (dctx.stream_reader(response.raw, read_across_frames=True) as reader,
                io.TextIOWrapper(reader, encoding="utf-8") as stream,
                open(path2pgn_file, "w", encoding="utf-8") as output):

                while (game := pgn.read_game(stream, Visitor=lambda: FilteredGameBuilder(self._passed_game_filter))) is not None:
                    if not game:
                        continue

                    self._export_clean_pgn(game, output)

                    fetched_games += 1

                    if fetched_games % 10000 == 0:
                        print(f"Games written: {fetched_games}")


    def _fetch_pgn_from_lichess_db(self) -> None:

        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            list(executor.map(self._fetch_individual_pgn_from_lichess_db,
                                     self._need_rebuild_urls,
                                     self._path2rebuild_files))


    def _compress_into_zst(self) -> None:
        """Compresses the pgn files into zst files"""

        compressor = zstd.ZstdCompressor()

        for filename in self.raw_files:
            path2raw_file = os.path.join(self.path2save_files, filename)
            path2zst_file = os.path.join(self.path2save_zst_files, f"{filename}.zst")
            try:
                with open(path2raw_file, "rb") as pgn_file:
                    with open(path2zst_file, "wb") as zst_file:
                        compressor.copy_stream(pgn_file, zst_file)
            except FileNotFoundError:
                print(f"The raw file: {path2raw_file} does not exist")

            print(f"Successfully compressed {path2raw_file} into {path2zst_file}")


    def _fetch_zip_files_from_elite(self, elite_url):
        try:
            print(f"Fetching {elite_url}")
            with requests.get(elite_url, stream=True) as response:
                response.raise_for_status()
                with ZipFile(io.BytesIO(response.content)) as zf:
                    zf.extractall(path=self.path2save_files)

        except requests.exceptions.HTTPError as err:
            print(f"The url: {elite_url} does not exists: {err}")

        except BadZipFile:
            print(f"No valid ZIP file available at {elite_url}")


    def _valid_pgn_file(self, path2raw_file: str):
        """Validates the pgn files: if opening and variation exists in the majority of games"""

        self._empty_opening_count, self._total_games = 0, 0


        with open(path2raw_file, "r") as pgn_file:
            while (headers := pgn.read_headers(pgn_file)) is not None:
                self._total_games += 1
                if headers.get("Opening", None) is None:
                    self._empty_opening_count += 1

        return False if self._empty_opening_count / self._total_games > self.empty_opening_threshold else True


    def _log_missing_opening_count (self, raw_filename):
        """Creates a .tsv file as a sanity check of the raw data fetching process"""

        self._logging_dict ["filename"].append(raw_filename)
        self._logging_dict ["missing_openings_count"].append(self._empty_opening_count)
        self._logging_dict ["total_games"].append(self._total_games)


    def fetch_pgn_data(self):
        """Main method of this object"""

        for elite_url, url2lichess_db, path2raw_file, raw_filename in zip(self.elite_db_urls,
                                                                          self.urls2lichess_db,
                                                                          self.path2raw_files,
                                                                          self.raw_files):

            if Path(path2raw_file).exists():
                print(f"{path2raw_file} already exists, it will be skipped...")
                continue

            self._fetch_zip_files_from_elite(elite_url)

            # First checks for missing files
            if not Path(path2raw_file).exists():
                self._need_rebuild_urls.append(url2lichess_db)
                self._path2rebuild_files.append(path2raw_file)
                continue

            # If the pgn file from the elite db is not valid, the file gets eliminated and re-build from lichess db

            if not self._valid_pgn_file(path2raw_file):
                Path(path2raw_file).unlink()
                self._need_rebuild_urls.append(url2lichess_db)
                self._path2rebuild_files.append(path2raw_file)
                print(f"Invalid file: {path2raw_file}. Too many missing openings!")
                self._log_missing_opening_count(raw_filename)

            else:
                print(f"{path2raw_file} is valid and successfully fetched!")

        pd.DataFrame(self._logging_dict).to_csv(self.log_filename, sep="\t", index=False)

        if len(self._need_rebuild_urls) > 0:
            self._fetch_pgn_from_lichess_db()

        self._compress_into_zst()


if __name__ == "__main__":
    pass
