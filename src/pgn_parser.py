"""
    Parses a .pgn file into a .jsonl file (for potentially loading into MongoDB). Some features have been omitted
    as they are somehow irrelevant for the analysis I am going to make. In concrete, I only kept:
        - Date
        - LichessURL
        - WhiteElo
        - BlackElo
        - WhiteTitle
        - BlackTitle
        - Result
        - ECO
        - Opening
        - Variation
        - TotalMoves
        - Moves stored as a 2D array like:
                                            [[e4, e5],
                                             [d4, d5],
                                             ...]

    For those cases where some data are missing: the Titles (very likely missing in many games), None is used instead of empty strings or missing column.

    Note that the opening and variation are separated for better grouping in the analysis, for instance:
        - If a game starts with 1. e4 c5 (Assuming to transposition) -> Sicilian Defence
        - From here, there would be tons of different variations -> Hyperaccelerated Dragon, Alapin, Najdorf...
    So these are stored separately.
"""

import os
from pathlib import Path

import json

import re

import chess.pgn as pgn

from concurrent.futures import ProcessPoolExecutor

from src.raw_data_fetcher import RawPgnDataFetcher


# Parameters

_YEARS = ("2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025")
_MONTHS = ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12")

ROOT_PATH2RAW_DATA = os.path.join(os.getcwd(), "data", "raw_data")
RAW_FILENAMES = ( f"lichess_elite_{year}-{month}.pgn" for year in _YEARS for month in _MONTHS)


# ROOT_PATH2PROCESSED_DATA = os.path.join(os.getcwd(), "data", "processed_data")
ROOT_PATH2PROCESSED_DATA = os.path.join(os.getcwd(), "data", "raw_data_json")

PROCESSED_FILENAMES = (f"lichess_elite_{year}-{month}.json" for year in _YEARS for month in _MONTHS)

MAX_WORKERS = 4

# Pgn2JsonParser

class Pgn2JsonParser:

    def __init__(self,
                 root_path2raw_data = ROOT_PATH2RAW_DATA,
                 raw_filenames = RAW_FILENAMES,
                 root_path2processed_data = ROOT_PATH2PROCESSED_DATA,
                 processed_filenames = PROCESSED_FILENAMES,
                 max_workers = MAX_WORKERS):


        if not Path(root_path2raw_data).exists() or not os.listdir(root_path2raw_data):
            print("Need to fetch the raw data...")
            self.raw_data_fetcher = RawPgnDataFetcher(root_path2raw_data)
            self.raw_data_fetcher.fetch_pgn_data()
        

        self.path2raw_data = [os.path.join(root_path2raw_data, filename) for filename in raw_filenames]

        self.root_path2processed_data = root_path2processed_data
        os.makedirs(root_path2processed_data, exist_ok=True)

        self.path2processed_data = [os.path.join(self.root_path2processed_data, filename) for filename in processed_filenames]

        self.max_workers = max_workers


    @staticmethod
    def _obtain_opening_and_variation(game: pgn.Game):
        """Retrieves the opening and variation from a game in pgn format"""

        opening_string = game.headers.get("Opening", "")
        
        if ":" in opening_string:
            opening_variation = opening_string.split(":")

            return {
                "opening": opening_variation[0],
                "variation": opening_variation[1]
            }
    
        else:
            return {
                "opening": opening_string,
                "variation": None
            }


    @staticmethod
    def _retrieve_moves(game: pgn.Game) -> list[list]:
        """Retrieves the moves from a game in pgn format and returns them as a 2D array:
            [[e4, e5],
             [d4, d5]]
        """

        return [
            move.split()
            for move in re.split(r"\d+\.", str(game.mainline_moves()))
            if move.strip()
        ]


    def _retrieve_information_from_game(self, game: pgn.Game) -> dict:
        moves = self._retrieve_moves(game)
        return {
            "Date": game.headers.get("Date", None),
            "LichessURL": game.headers.get("LichessURL", None),
            "WhiteElo": game.headers.get("WhiteElo", None),
            "BlackElo": game.headers.get("BlackElo", None),
            "WhiteTitle": game.headers.get("WhiteTitle", None),
            "BlackTitle": game.headers.get("BlackTitle", None),
            "Result": game.headers.get("Result", None),
            "ECO": game.headers.get("ECO", None),
            "Opening": self._obtain_opening_and_variation(game).get("opening", None),
            "Variation": self._obtain_opening_and_variation(game).get("variation", None),
            "TimeControl": game.headers.get("TimeControl", None),
            "TotalMoves": len(moves),
            "Moves": moves,
        }

    def _parse_individual_pgn2json(self, raw_file, json_file):
        """Parses .pgn files into .json files for later loading in the database."""

        # for raw_file, json_file in zip(self.path2raw_data, self.path2processed_data):
        print(f"Parsing {raw_file}...")
        game_counter = 0
        # No need to re-build a .json file if exists

        with (open(raw_file, "r") as pgn_file,
              open(json_file, "w") as processed_file):
            while (game:= pgn.read_game(pgn_file)) is not None:
                game_counter += 1
                game_data = self._retrieve_information_from_game(game)
                processed_file.write(json.dumps(game_data, ensure_ascii=False) + "\n")

                if game_counter % 10000 == 0:
                    print(f"Parsed {game_counter} games.")

        print(f"Successfully parsed into {json_file}")


    def parse_pgn2json(self):
        """The main method -> Allows parsing max_worker files at once."""

        pending_raw_file, pending_json_file = [], []

        for raw_file, json_file in zip(self.path2raw_data, self.path2processed_data):
            if not Path(json_file).exists():
                pending_raw_file.append(raw_file)
                pending_json_file.append(json_file)
            else:
                print(f"{json_file} already exists, skipping...")

        with ProcessPoolExecutor(max_workers=self.max_workers) as executor:
            list(executor.map(self._parse_individual_pgn2json,
                              pending_raw_file,
                             pending_json_file))

        print("All files has been parsed successfully!")