# Notes on the cloud (Azure and Snowflake)

This project runs on one machine with DuckDB and files. **Nothing here has been deployed to a cloud.**
These notes show how each piece would map to Azure and Snowflake, and what I would change.

## Mapping

| In this project | On Azure | On Snowflake |
|---|---|---|
| CSV files from hatchery, farm and lab (`data/incoming/`) | Azure Blob Storage container (or Data Lake Storage Gen2), one folder per source and date | an external *stage* pointing to that container |
| `load_staging.py`: raw copy into `stg_*` tables, all text | Azure Data Factory *Copy* activity, or the same Python in an Azure Function / Container Apps job | `COPY INTO stg_animals FROM @stage/...` |
| DuckDB working database | Azure Database for PostgreSQL (flexible server) or Azure SQL Database | a database with schemas such as `RAW`, `CLEAN` and `REPORTING` |
| `data_load_log`, `dq_issues` | same tables, same idea | same tables, or `COPY_HISTORY` plus a log table |
| The 20 SQL checks in `07_checks.sql` | the same SQL, with small dialect changes | the same SQL, with small dialect changes |
| "Run every night" (today: `make`) | Data Factory trigger, or a GitHub Actions schedule | Snowflake *Tasks* (`CREATE TASK ... SCHEDULE`) |
| Reports (R, Excel) | the same scripts on a small VM or container; Power BI on top of the clean tables | the same, reading from `CLEAN` |
| Genetic evaluation | a VM or batch job with the evaluation software (it is memory-heavy for big pedigrees) | not a Snowflake job |
| Passwords and connection strings | Azure Key Vault, never in the repository | Snowflake key-pair or SSO, secrets in Key Vault |

## What a Snowflake version of the first step could look like

An untested sketch, to show the idea. The staging tables keep every column as text, exactly as here.

```sql
-- once: where the files arrive
CREATE STAGE incoming
  URL = 'azure://<storage-account>.blob.core.windows.net/incoming/'
  STORAGE_INTEGRATION = <integration_name>;

-- every load: raw copy, nothing rejected because of a wrong value
COPY INTO stg_animals
  FROM @incoming/animals_hatchery.csv
  FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '"');
```

## SQL differences to expect when moving from DuckDB

| DuckDB (this project) | Snowflake |
|---|---|
| `STRING_AGG(x, ',')` | `LISTAGG(x, ',')` |
| `TRY_STRPTIME(text, '%d/%m/%Y')` | `TRY_TO_DATE(text, 'DD/MM/YYYY')` |
| `BOOL_OR(x)` | `BOOLOR_AGG(x)` |
| `read_csv(...)` in a query | `COPY INTO` from a stage |
| `COPY (query) TO 'file.csv'` | `COPY INTO @stage/file.csv FROM (query)` |

Every SQL file would need to be run against a test database to find the rest.

## What I would add first

1. **Raw files are never changed or deleted**; every load gets an id (already done in `data_load_log`).
2. **Environments**: a development and a production database, deployed from the repository.
3. **Alerts**: a failed load or a rise in data quality issues sends a message to the team.
4. **Access control**: genotypes and pedigrees are the core asset of a breeding company, so roles and
   an audit trail matter more than speed.
5. **Cost**: shut down compute that is not in use (both platforms charge for running time).
