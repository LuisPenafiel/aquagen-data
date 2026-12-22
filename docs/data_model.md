# Data model

Relational model for a simulated aquaculture breeding programme
(gilthead sea bream, *Sparus aurata*). GitHub renders the diagram below automatically.

```mermaid
erDiagram
    BATCHES ||--o{ ANIMALS : "spawned in"
    ANIMALS ||--o{ ANIMALS : "sire / dam of"
    ANIMALS ||--o{ PHENOTYPES : "measured"
    ANIMALS ||--o{ LAB_SAMPLES : "sampled"
    LAB_SAMPLES ||--o{ GENOTYPES : "genotyped from"
    SNPS ||--o{ GENOTYPES : "variant"
    DATA_LOAD_LOG ||--o{ PHENOTYPES : "loaded by"
    ANIMALS ||--o| BREEDING_VALUES : "evaluated"

    BATCHES {
        int batch_id PK
        date spawn_date
        string site
        string notes
    }
    ANIMALS {
        int animal_id PK
        string sex
        date birth_date
        int sire_id FK
        int dam_id FK
        int generation
        int batch_id FK
    }
    PHENOTYPES {
        int phenotype_id PK
        int animal_id FK
        string trait
        float value
        string unit
        date measured_on
        int load_id FK
    }
    LAB_SAMPLES {
        int sample_id PK
        int animal_id FK
        date collected_on
        float dna_quality
    }
    SNPS {
        int snp_id PK
        int chromosome
        int position
    }
    GENOTYPES {
        int sample_id FK
        int snp_id FK
        int genotype "0, 1, 2 or NULL"
    }
    BREEDING_VALUES {
        int animal_id PK
        float ebv_weight "estimated breeding value, g"
        float inbreeding "from the pedigree"
    }
    DATA_LOAD_LOG {
        int load_id PK
        string source_file
        datetime loaded_at
        int rows_loaded
        string status
        string message
    }
```

## Design notes

- **Pedigree** lives in `animals` through `sire_id` and `dam_id`. Founders have `NULL` parents.
  These two columns are deliberately **not** foreign keys: real pedigrees contain unknown or
  wrong parents, so we load them and report them (Day 4) instead of rejecting the whole file.
- **Phenotypes** use a long format (one row per animal, trait and date), so new traits
  can be added without changing the schema.
- **Genotypes** store allele dosage (0, 1, 2) per sample and SNP. `NULL` means a missing call.
- **Traceability**: every load is recorded in `data_load_log`, and phenotype rows point
  back to the load that created them.

Incoming files are first copied, as text, into `stg_*` tables (see [data_flow.md](data_flow.md)).

Implemented in [`sql/01_schema.sql`](../sql/01_schema.sql). Constraints (`CHECK`, `UNIQUE`,
foreign keys) protect the core relationships; data quality problems that constraints cannot
catch are handled by the validation step (Day 4).
- **`breeding_values`** (Day 7) is not loaded from a file: `python/genetic_evaluation.py` creates it
  in the working database from the clean tables. It is dropped whenever `promote.py` reloads the
  animals, because the estimates would be out of date.
- **`true_breeding_values`** exists only in the answer-key database `aquagen.duckdb`. Nobody knows
  the true breeding value of a real animal; here it is known because the data is simulated, and it
  is used only to check the estimates.
- **`data_corrections`** (Day 8) is the audit trail of the corrections sent by the sources: one row per
  correction with the old and new value, `applied` or `rejected`, and the reason. `v_issue_status` joins it
  with `dq_issues` to show whether each issue is `automatic`, `resolved` or `open`.
