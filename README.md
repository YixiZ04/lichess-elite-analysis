# Lichess elite games analysis

---

# 1. Introduction
This repo contains the code behind an ETL (Extract, Transform & Load) pipeline designed for analyzing Lichess Elite Games from 2018-2025, both inclusive.

```mermaid
flowchart TB
    subgraph E["1 · EXTRACT"]
        direction LR
        A["Lichess Elite Database<br/>Monthly ZIP"] -->|Valid PGN| P["python-chess<br/>Parse metadata and moves"]
        A -->|Missing or invalid| C["Lichess Open Database<br/>Filter PGN.ZST by Elo<br/>and time control"]
        C --> P
    end

    subgraph T["2 · TRANSFORM · PySpark"]
        direction LR
        D["Handle missing dates<br/>January–February 2018"] --> F["Standardize Elo criteria<br/>2300+ vs 2500+"]
        F --> G["Extract Year and Month<br/>Handle nulls and whitespace<br/>Enforce data types"]
    end

    subgraph L["3 · LOAD · MongoDB"]
        direction LR
        H["LichessEliteGames.json<br/>One game per line"] --> I["PyMongo<br/>Concurrent batch inserts"]
        I --> J[("EliteGamesAnalysis<br/>LichessEliteGames")]
    end

    E -->|Monthly JSON Lines| T
    T -->|Single consolidated JSON file| L

    style E fill:#eff6ff,stroke:#60a5fa,color:#172554
    style T fill:#fffbeb,stroke:#d97706,color:#502f0a
    style L fill:#ecfdf5,stroke:#059669,color:#064e3b
    classDef step fill:#ffffff,stroke:#64748b,color:#0f172a
    class A,C,P,D,F,G,H,I,J step
```


## 1.1. How is an 'elite' game defined?

The filter applied here is adapted from the one used by nikonoel for the design of [Lichess Elite Database](https://database.nikonoel.fr/):
```
    1. 2300+ vs 2500+
    2. Non-bullet games
```

This filter has been applied for games from 2018-2025 (both inclusive), as difference to the games recorded before 02-2022 in the Lichess Elite Database, where the filter of 2200+ vs 2400+ were used instead.

---

## 1.2. Why not using all data from Lichess Open Database?

Because of the hardware and time limitations. Even if I applied another filter (1800+/2000+ ELO), my 512 GB SSD can not handle this big amount of data. Not even mentioning the time of processing it will take.
The current "hybrid" ETL pipeline (see [Section 2](#2-etl-pipeline)), it takes ~3 days to complete. So, if I had to fetch everything from [Lichess Open Database](https://database.lichess.org/), it can easily take ~2 weeks, which would not even complete before my deadline.

So, thanks to the current Elite Database, I could design this pipeline to save time and resources, whilst having enough data to support the analysis I wanted to do.

# 2. ETL pipeline

**ETL** (Extract, Transform, Load) pipeline has been preferred to **ELT** (Extract, Load, Transform) pipeline due to the same limitations, but it also suits better to this project as the data will not be changing after processing.

## 2.1. Extract 

A small "hybrid" approach has been applied:

* Mainly fetch data from the Elite Database.
* If missing data (<2020, and Dec-2025) or not valid data (Feb-2023 to Feb-2024), then the file is build from Lichess Open Database using the filter described in [Section 1.1.](#11-how-is-an-elite-game-defined):
  * Missing Date
  * Missing opening name and variation

An interesting point to mention is that, both Database have the files differently compressed, namely, .zst for Lichess Open Database and .zip from the elite one. 
But at the end, all files converted in .pgn format are stored in `./data/raw_data`.

After having .pgn files, they must be converted to either .csv/.tsv/.json files for later processing with `Pyspark`. In this case, .json format was preferred. In the middle of conversion, some metadata has been excluded to save space.

## 2.2. Transform

The processing included these points:
* Re-filtering files that had another filter (2200+ vs 2400+) from Elite Database.
* Converting `Date` column to `Year` and `Month` columns, eliminating the exact day, as it has no importance for the analysis.
* Filling NA values of some columns.
* Dropping NA values after it, make sure that all remaining data has value.
* Trimming blank spaces present in some values.
* Fix the Data type for each "column" of the documents of the only collection.

As a result, a single .json file is produced, which will be loaded to `MongoDB`

## 2.3. Load

`MongoDB` was chosen as the database to use, not only because the course is called *NoSQL Databases*, but also it is more convenient to store the moves as 2D arrays.

For it, `Pymongo` is used, and the loading is done by batch.

---

# 3. Code details

In many cases, `ProcessPoolExecutor` was implemented to accelerate the process. But the main bottleneck lies on the raw data fetching.

This is the correspondence of the pipeline to the scripts:

| Stage | Module | Responsibility |
|-------|--------|----------------|
| Extract | `raw_data_fetcher.py` | Download, validate and reconstruct monthly PGN files |
| Extract | `pgn_parser.py` | Extract game metadata, openings, variations and moves into JSON |
| Transform | `spark_data_processor.py` | Filter, clean, validate and standardize game records |
| Load | `mongo_data_loader.py` | Stream JSON documents and insert batches concurrently into MongoDB |
| Orchestration | `main.py` | Coordinate the complete ETL execution |

---

# 4. Author's note

This project is not the most precise and accurate analysis, as more information is needed and a more robust pipeline should be elaborated. As for now, we can only trust in the original databases had good-qualities and no duplicates at all. In this pipeline, no duplicate detection has been elaborated. 
With this being said, this project has the main purpose for me to learn new concepts and build some experience,

**And if you have interest in using this code, feel free to use it**

Contact: leonzhangcoc@gmail.com (Yixi Zhang)

# 5. Acknowledgments

Huge thanks to **Lichess** and **nikonoel** for the data they released:

- Lichess.org: https://lichess.org/
- Lichess Open Database: https://database.lichess.org/
- Lichess Elite Database (nikonoel): https://database.nikonoel.fr/


