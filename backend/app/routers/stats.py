from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import text

from app.core.security import Admin
from app.db.session import Database
from app.routers.sections import TermQuery
from app.schemas.stats import AuditSummary, EnrollmentSeries, HotCourses, StatsOverview

router = APIRouter(prefix="/stats", tags=["stats"])

OVERVIEW = text("""
SELECT
    (SELECT count(*) FROM enrollments WHERE status = 'ACTIVE') AS total_enrollments,
    count(*) FILTER (WHERE enrolled_count < capacity) AS open_sections,
    coalesce(avg(enrolled_count::numeric / capacity), 0) AS avg_utilization,
    (SELECT count(*) FROM waitlist_entries WHERE status = 'WAITING') AS waitlist_total,
    coalesce(
        (SELECT value = 'true' FROM system_config WHERE key = 'selection_open'),
        false
    ) AS selection_open
FROM sections s
JOIN courses c ON c.id = s.course_id
WHERE NOT c.archived
""")
HOT_COURSES = text("""
SELECT c.name AS course_name, count(*) AS picks
FROM enrollments e
JOIN sections s ON s.id = e.section_id
JOIN courses c ON c.id = s.course_id
WHERE e.status = 'ACTIVE'
GROUP BY c.id, c.name
ORDER BY picks DESC, c.id
LIMIT :limit
""")
ENROLLMENT_SERIES = text("""
WITH bounds AS (
    SELECT statement_timestamp() AS end_at,
           statement_timestamp() - make_interval(hours => :hours) AS start_at
), events AS (
    SELECT date_bin('5 minutes', a.created_at, TIMESTAMPTZ '2000-01-01 00:00:00+00') AS ts,
           count(*) AS count
    FROM audit_log a
    JOIN sections s ON s.id = a.section_id
    CROSS JOIN bounds b
    WHERE a.created_at >= b.start_at AND a.created_at < b.end_at
      AND a.action IN ('ENROLL', 'PROMOTE')
      AND s.term = :term
    GROUP BY 1
)
SELECT bucket.ts, coalesce(events.count, 0) AS count
FROM bounds b
CROSS JOIN LATERAL generate_series(
    date_bin('5 minutes', b.start_at, TIMESTAMPTZ '2000-01-01 00:00:00+00'),
    b.end_at,
    INTERVAL '5 minutes'
) AS bucket(ts)
LEFT JOIN events ON events.ts = bucket.ts
WHERE bucket.ts < b.end_at
ORDER BY bucket.ts
""")
AUDIT_SUMMARY = text("""
WITH section_counts AS (
    SELECT s.id, s.capacity, s.enrolled_count,
           count(e.id) AS actual
    FROM sections s
    LEFT JOIN enrollments e ON e.section_id = s.id AND e.status = 'ACTIVE'
    GROUP BY s.id
)
SELECT id AS section_id, capacity, enrolled_count, actual,
       enrolled_count - actual AS drift
FROM section_counts
WHERE enrolled_count <> actual OR greatest(enrolled_count, actual) > capacity
ORDER BY id
""")
RECENT_ACTIVITY = text("""
SELECT id, actor_id, section_id, action, created_at
FROM audit_log
ORDER BY created_at DESC, id DESC
LIMIT 50
""")


@router.get("/overview")
async def stats_overview(user: Admin, db: Database) -> StatsOverview:
    result = await db.execute(OVERVIEW)
    return StatsOverview.model_validate(result.mappings().one())


@router.get("/hot-courses")
async def hot_courses(
    user: Admin, db: Database, limit: Annotated[int, Query(ge=1)] = 10,
) -> HotCourses:
    result = await db.execute(HOT_COURSES, {"limit": limit})
    return HotCourses.model_validate({"items": result.mappings().all()})


@router.get("/enrollment-series")
async def enrollment_series(
    user: Admin, db: Database, term: TermQuery, hours: Annotated[int, Query(ge=1, le=168)] = 6,
) -> EnrollmentSeries:
    result = await db.execute(ENROLLMENT_SERIES, {"term": term, "hours": hours})
    return EnrollmentSeries.model_validate({"points": result.mappings().all()})


@router.get("/audit")
async def stats_audit(user: Admin, db: Database) -> AuditSummary:
    discrepancies = await db.execute(AUDIT_SUMMARY)
    activity = await db.execute(RECENT_ACTIVITY)
    return AuditSummary.model_validate({
        "discrepancies": discrepancies.mappings().all(),
        "activity": activity.mappings().all(),
    })
