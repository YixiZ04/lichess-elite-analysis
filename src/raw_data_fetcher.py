"""Send requests to a set of URLs to fetch the raw .zst data and stores the decompressed .pgn files"""
from asyncio import exceptions

import chess
import requests
import zstandard as zstd
import io

import os

from pathlib import Path
from zipfile import ZipFile, BadZipFile

import chess.pgn as pgn

# Parameters

SEED_URL = "https://database.nikonoel.fr/lichess_elite_"
YEARS = ("2022", "2023", "2024", "2025")
MONTHS = ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12")

URLS2RAW_DATA = ( f"{SEED_URL}{year}-{month}.zip" for year in YEARS for month in MONTHS )

URL4MISSING_DATA = "https://database.lichess.org/standard/lichess_db_standard_rated_2025-12.pgn.zst" # Dec 2025

MISSING_FILENAME = "lichess_elite_2025-12.pgn"

## The filter is 2500 vs 2300
ALLOWED_ELO = 2300  # If one player has >= 2300 it's ok
MIN_ELO = 2500      # Only if the other player had >= 2500

MIN_TIME = 180      # Minimum time control (Exclude bullet games)

PATH2SAVE_FILES = os.path.join(os.getcwd(), "data", "raw_data")

RAW_FILES = (f"lichess_elite_{year}-{month}.pgn" for year in YEARS for month in MONTHS )

PATH2SAVE_ZST_FILES = os.path.join(os.getcwd(), "data", "zst_files")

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
                 url4missing_data= URL4MISSING_DATA,
                 missing_filename = MISSING_FILENAME,
                 allowed_elo = ALLOWED_ELO,
                 min_elo = MIN_ELO,
                 min_time = MIN_TIME,
                 path2save_files=PATH2SAVE_FILES,
                 raw_files = RAW_FILES,
                 path2save_zst_files = PATH2SAVE_ZST_FILES):

        self.urls = list(urls2raw_data)

        self.url4missing_data = url4missing_data

        self.allowed_elo = allowed_elo
        self.min_elo = min_elo

        self.min_time = min_time

        self.path2save_files = path2save_files
        os.makedirs(self.path2save_files, exist_ok=True)

        self.path2missing_file = os.path.join(path2save_files, missing_filename)

        self.raw_files = raw_files

        self.path2save_zst_files = path2save_zst_files
        os.makedirs(self.path2save_zst_files, exist_ok=True)


    @staticmethod
    def _convert_raw_time_control(raw_time_control_string):
        """
            The time control that comes with the pgn files are annotated as starting_time+increment
            And for classifying a game, it has to be converted into a single number, and in case of Lichess, that number is calculated as:
                                        starting_time + 40*increment
        """

        if len(raw_time_control_string) == 0 or raw_time_control_string[0] == "-":
            return -10000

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

        pgn_exporter = pgn.StringExporter(comments=False,
                                          variations=False,
                                          columns=80)

        clean_pgn = game.accept(pgn_exporter)

        print(clean_pgn, file=output, end="\n\n")


    def fetch_missing_pgn(self) -> None:
        """In this case, data of Dec 2025 is missing. Thus, it should be fetched from another url and applied the correct filters."""

        fetched_games = 0

        with requests.get(self.url4missing_data, stream=True) as response:
            response.raise_for_status()

            dctx = zstd.ZstdDecompressor()

            with (dctx.stream_reader(response.raw, read_across_frames=True) as reader,
                io.TextIOWrapper(reader, encoding="utf-8") as stream,
                open(self.path2missing_file, "w", encoding="utf-8") as output):

                while (game := pgn.read_game(stream, Visitor=lambda: FilteredGameBuilder(self._passed_game_filter))) is not None:
                    if not game:
                        continue

                    self._export_clean_pgn(game, output)

                    fetched_games += 1

                    if fetched_games % 1000 == 0:
                        print(f"Games written: {fetched_games}")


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


    def fetch_png_data(self):
        """Main method of this object"""

        if not Path(self.path2missing_file).exists():
            print("The missing file does not exist... It will be created.")
            self.fetch_missing_pgn()

        for url in self.urls:
            try:
                print(f"Fetching {url}")
                with requests.get(url, stream=True) as response:
                    response.raise_for_status()
                    with ZipFile(io.BytesIO(response.content)) as zf:
                        zf.extractall(path=self.path2save_files)
            except requests.exceptions.HTTPError as err:
                print(f"The url: {url} does not exists: {err}")

            except BadZipFile:
                print(f"No valid ZIP file available at {url}")

        self._compress_into_zst()


if __name__ == "__main__":
    pass
