from src.raw_data_fetcher import RawPgnDataFetcher
from src.pgn_parser import Pgn2JsonParser

if __name__ == "__main__":
    # fetcher = RawPgnDataFetcher()
    # fetcher.fetch_png_data()
    parser = Pgn2JsonParser()
    parser.parse_pgn2json()
