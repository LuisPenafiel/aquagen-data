# Data quality rules

All checks are SQL queries in [`sql/07_checks.sql`](../sql/07_checks.sql), run by `python/validate.py`.
Reference ranges: body weight 50-1500 g, body length 10-60 cm, DNA quality 1.0-2.5.

## Animals and pedigree

| Check | Rule | Action |
|---|---|---|
| `duplicate_animal_id` | the same animal id appears more than once | `drop_duplicate` |
| `missing_birth_date` | birth date empty or unreadable; estimated from the spawn date of its batch | `fix` |
| `sex_coding` | sex written as Male, f, FEMALE... instead of M / F | `fix` |
| `invalid_sex` | sex empty or not recognisable | `quarantine` |
| `unknown_parent` | sire or dam id is not in the animal list | `set_null` |
| `self_parent` | an animal is its own sire or dam | `set_null` |
| `parent_not_older` | a parent was born on or after the offspring | `set_null` |
| `wrong_sex_parent` | the sire is not male or the dam is not female | `set_null` |

## Phenotypes

| Check | Rule | Action |
|---|---|---|
| `non_numeric_value` | the value cannot be read as a number | `quarantine` |
| `bad_date_format` | the date is not dd/mm/yyyy | `quarantine` |
| `unknown_trait` | trait is not body_weight or body_length | `quarantine` |
| `unknown_animal` | the animal is not in the animal list | `quarantine` |
| `unit_error` | weight given in kg; converted to grams | `fix` |
| `missing_value` | empty value | `quarantine` |
| `outlier_value` | value outside the reference range | `quarantine` |
| `date_before_birth` | measured before the animal was born | `quarantine` |
| `duplicate_row` | same animal, trait and date sent twice | `drop_duplicate` |

## Laboratory

| Check | Rule | Action |
|---|---|---|
| `dna_quality_out_of_range` | DNA quality outside the reference range; its genotypes are not loaded either | `quarantine` |
| `invalid_genotype_code` | genotype is not 0, 1 or 2 (or empty) | `set_null` |
| `mendelian_error` | child and parent are homozygous for opposite alleles (0 and 2), which is genetically impossible | `set_null` |

## Format conversions (not errors)

The farm file uses a decimal comma (`452,5`) and dates as dd/mm/yyyy. The loader converts them
to numbers and dates when building the final tables.

## Checks on the final tables

After loading, `python/promote.py` verifies that the final tables have no wrong-sex parents, no
parents younger than offspring, no values outside the reference ranges, no measurements before
birth and no genotype conflicts between parent and child.
