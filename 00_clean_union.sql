-- Clean union of all EHR (PCE) access-log tables, 2018-2022.
-- Read-only: run as a SELECT or wrap in a view/materialized view.
-- Cleaning rules (see paper/00_data_and_cleaning.md):
--   R1. url_2019_1S was loaded twice (identical rows, half tagged COD_MODULO='INT'): keep only COD_MODULO='URL'.
--   R2. url_*_2S tables start on 06-01 and duplicate June from url_*_1S: keep only rows from 07-01 on.
--       (new_table_combined_data2 equals the URL union after R1+R2: 8,573,932 rows.)
--   R3. Access channel 9 (SClinico nursing) exists only in 2018 and 2019-03..2020-07 and is otherwise
--       logged as channel 1: canal_sclinico merges 1 and 9.
--   R4. Patient ages below 0 or above 110 are set to missing.
-- MCDT is excluded from the time series: a single small table, not split by year.

with raw as (
    select 'CON' as modulo, * from (
        select * from public."con_2018_1T" union all select * from public."con_2018_2T" union all
        select * from public."con_2018_3T" union all select * from public."con_2018_4T" union all
        select * from public."con_2019_1T" union all select * from public."con_2019_2T" union all
        select * from public."con_2019_3T" union all select * from public."con_2019_4T" union all
        select * from public."con_2020_1T" union all select * from public."con_2020_2T" union all
        select * from public."con_2020_3T" union all select * from public."con_2020_4T" union all
        select * from public."con_2021_1T" union all select * from public."con_2021_2T" union all
        select * from public."con_2021_3T" union all select * from public."con_2021_4T" union all
        select * from public."con_2022_1T" union all select * from public."con_2022_2T" union all
        select * from public."con_2022_3T" union all select * from public."con_2022_4T") c
    union all select 'INT', * from (
        select * from public."INT_2018" union all select * from public."INT_2019" union all
        select * from public."INT_2020" union all select * from public."INT_2021" union all
        select * from public."INT_2022") i
    union all select 'URG', * from (
        select * from public."URG_2018" union all select * from public."URG_2019" union all
        select * from public."URG_2020" union all select * from public."URG_2021" union all
        select * from public."URG_2022") u
    union all select 'HDI', * from (
        select * from public."hdi_2018" union all select * from public."hdi_2019" union all
        select * from public."hdi_2020" union all select * from public."hdi_2021" union all
        select * from public."hdi_2022") h
    union all select 'DOC', "SESSIONID", "UTILIZADOR", "DTA_ACESSO_INICIAL", "DTA_ACESSO_UTENTE",
        "TIPO_ACESSO", "DES_ACESSO", null::double precision, "ID_EPISODIO", "COD_MODULO", "TIPO_EPISODIO",
        "IP", "NUM_SEQUENCIAL", "IDADE", "DATA_EPISODIO", "COD_TIPO_EPISODIO", "DES_TIPO_EPISODIO"
    from (
        select * from public."DOC_2018" union all select * from public."DOC_2019" union all
        select * from public."DOC_2020" union all select * from public."DOC_2021" union all
        select * from public."DOC_2022") d
),
url as (
    -- URL = viewing MCDT results (TIPO_CODIGO: L = lab, R = imaging); DES_TIPO_EPISODIO is the exam name.
    select 'URL' as modulo, "SESSIONID", "UTILIZADOR", "DTA_ACESSO_INICIAL", "DTA_ACESSO_UTENTE",
        "TIPO_ACESSO", "DES_ACESSO", "TIPO_CODIGO", "ID_EPISODIO", 'URL' as "COD_MODULO", "TIPO_EPISODIO",
        "IP", "NUM_SEQUENCIAL", "IDADE", "DATA_EPISODIO", null::bigint as "COD_TIPO_EPISODIO", "DES_TIPO_EPISODIO"
    from public.new_table_combined_data2
)
select
    modulo,
    "SESSIONID"          as session_id,
    "UTILIZADOR"         as user_id,
    "DTA_ACESSO_UTENTE"  as accessed_at,
    case when "TIPO_ACESSO" in (1, 9) then 1 else "TIPO_ACESSO" end as channel,
    "ID_EPISODIO"        as episode_id,
    "DATA_EPISODIO"      as episode_date,   -- date of the episode whose record was viewed, not of the current encounter
    "NUM_SEQUENCIAL"     as patient_id,
    case when "IDADE" < 0 or "IDADE" > 110 then null else "IDADE" end as patient_age,
    "IP"                 as ip,
    "COD_TIPO_EPISODIO"::text as specialty_code,
    "DES_TIPO_EPISODIO"  as specialty_or_exam,
    "TIPO_CODIGO"::text  as exam_kind
from (
    select modulo, "SESSIONID", "UTILIZADOR", "DTA_ACESSO_UTENTE", "TIPO_ACESSO", "ID_EPISODIO",
           "DATA_EPISODIO", "NUM_SEQUENCIAL", "IDADE", "IP", "COD_TIPO_EPISODIO"::text as "COD_TIPO_EPISODIO",
           "DES_TIPO_EPISODIO", null::text as "TIPO_CODIGO"
    from raw
    union all
    select modulo, "SESSIONID", "UTILIZADOR", "DTA_ACESSO_UTENTE", "TIPO_ACESSO", "ID_EPISODIO",
           "DATA_EPISODIO", "NUM_SEQUENCIAL", "IDADE", "IP", null, "DES_TIPO_EPISODIO", "TIPO_CODIGO"
    from url
) all_rows;
