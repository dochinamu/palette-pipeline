-- 퍼널 집계 (앱 대시보드 재료, 파이프라인 판정에는 안 씀)
-- 들어온 사람 → 담은 사람 → 다음 끼니 찾기 누른 사람 → 다음 끼니 담은 사람 → 다시 온 사람
-- Supabase project palette-kitchen-app의 SQL Editor에서 실행. 사람 단위, 처음 들어온 글(first touch)에 붙인다.
-- 제외 규칙은 config/exclusions.json과 맞춘다(본인 익명 id, facebook 리퍼러 봇).
-- 단계 정의
--   들어온: visits에 한 번 이상
--   담은: recipes에 course_from이 비어 있는 레시피 1개 이상 (처음 고른 메뉴나 가져온 레시피)
--   다음 끼니 찾기: events name = 'next_menus_start' ("이 재료로 다음 끼니 찾기" 버튼)
--   다음 끼니 담은: recipes에 course_from이 있는 레시피 1개 이상 (이어 먹기 코스에서 담음)
--   다시 온: 서로 다른 날짜(KST)에 visits 2일 이상
with v as (
  select * from visits
  where created_at >= '2026-11-30 09:00:00+00'
    and user_id not in ('8beb0cbc-873b-4fbf-8828-92e9a80c4c71')
    and coalesce(referrer, '') not ilike '%facebook.com%'
), first_touch as (
  select distinct on (user_id)
    user_id,
    coalesce(utm_source, '(없음)') as source,
    coalesce(utm_content, '-') as content,
    created_at as first_at
  from v
  order by user_id, created_at
), u as (
  select f.*,
    exists (select 1 from recipes r where r.user_id = f.user_id and r.course_from is null) as saved,
    exists (select 1 from events e where e.user_id = f.user_id and e.name = 'next_menus_start') as clicked_next,
    exists (select 1 from recipes r where r.user_id = f.user_id and r.course_from is not null) as saved_next,
    (select count(distinct (v2.created_at at time zone 'Asia/Seoul')::date) from v v2 where v2.user_id = f.user_id) as days
  from first_touch f
)
select source, content,
  count(*) as entered,
  count(*) filter (where saved) as saved,
  count(*) filter (where clicked_next) as clicked_next,
  count(*) filter (where saved_next) as saved_next,
  count(*) filter (where days >= 2) as returned
from u
group by 1, 2
order by 1, 2;
