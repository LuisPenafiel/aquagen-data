-- Day 2: views

-- One row per animal with weight and length side by side (wide format).
CREATE VIEW v_phenotypes_wide AS
SELECT
    a.animal_id,
    a.sex,
    a.generation,
    a.batch_id,
    a.sire_id,
    a.dam_id,
    MAX(CASE WHEN p.trait = 'body_weight' THEN p.value END) AS body_weight_g,
    MAX(CASE WHEN p.trait = 'body_length' THEN p.value END) AS body_length_cm
FROM animals AS a
LEFT JOIN phenotypes AS p ON p.animal_id = a.animal_id
GROUP BY ALL;
