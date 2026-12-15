-- Persistence of flagged users (manuscript v0.4, RQ3) and pooled user-day share.
-- Fixed thresholds: internal p99 37 / p99.9 86; external 18 / 27 (2018-2022 excl. 2020).
create temp table ud as
with strata as (select user_id, case when bool_and(channel=3003) then 'external' else 'internal' end st
                from public.mv_acessos group by 1)
select s.st, m.user_id, m.accessed_at::date dd, count(distinct patient_id) p
from public.mv_acessos m join strata s using(user_id) where accessed_at < '2023-01-01' group by 1,2,3;

select 'share_internal_userdays', round(avg((st='internal')::int),3) from ud;

create temp table fu as
select st, user_id, extract(year from dd)::int y,
       count(*) filter (where p > case when st='internal' then 37 else 18 end) d99,
       count(*) filter (where p > case when st='internal' then 86 else 27 end) d999
from ud group by 1,2,3;

-- flagged in year t and active in t+1: how many flagged again
select a.st, a.y, b.y as next_y,
       count(*) filter (where a.d99>0) n99,  count(*) filter (where a.d99>0 and b.d99>0) again99,
       count(*) filter (where a.d999>0) n999, count(*) filter (where a.d999>0 and b.d999>0) again999
from fu a join fu b on a.st=b.st and a.user_id=b.user_id and b.y=a.y+1 group by 1,2,3 order by 1,2;

-- concentration of flagged user-days in users flagged in >= 2 years (excl. 2020)
with t as (select st, user_id, sum(d99) d, count(*) filter (where d99>0) yrs from fu where y<>2020 group by 1,2)
select st, count(*) filter (where d>0) users, sum(d) days,
       round(sum(d) filter (where yrs>=2)::numeric/sum(d),3) share_days_multi_year,
       round(avg((yrs>=2)::int) filter (where d>0),3) share_users_multi_year
from t group by 1;
