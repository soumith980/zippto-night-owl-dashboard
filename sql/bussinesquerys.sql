-- Select the appropriate database in your private SQL client before running.
-- Set @night_store_cost_per_store_night in your private session before queries 6-7.
-- The internal cost rate is intentionally not included in this public copy.
-- Expected tables:
-- zippto_orders: loaded cleaned/merged order data, with created_at stored as IST.
-- zippto_stores: store dimension data.
-- For questions 10-11, also load raw orders.csv as zippto_raw_orders.
-- For question 12, also load experiment_assignment.csv as
-- zippto_experiment_assignment.

-- 1. Delivered orders across all 16 weeks.
select status,count(order_id) from cleaned_orders group by status;
select count(order_id) from cleaned_orders where status="DELIVERED";


-- 2. Net GMV by city since launch, ranked highest to lowest.
with  city_net_gmv as(
select city,sum(after_refund_gmv) as net_GMV from zippto_orders where date>="2026-09-28" and status="DELIVERED" group by city
)select city,net_GMV, dense_rank() over(order by net_GMV desc) as city_rank from city_net_gmv;

-- 3. Night-order share since launch. Night is 00:00 through 03:59 IST.

select round((select count(*) from zippto_orders where status="DELIVERED" and hour_band="night" and date>="2026-09-28")*100/(select count(*) from zippto_orders where status="DELIVERED" and date>="2026-09-28"),2)as night_orders_shere;

-- 4. Average GMV for night and day orders since launch.
select hour_band,round(avg(gmv),2)as average_order_value
from zippto_orders
where status="DELIVERED" and date>="2026-09-28" group by hour_band;


-- 5. On-time delivery percentage for night and day since launch.
with on_time_orders as(
select hour_band,count(*) as total_orders,
sum(case when promised_minutes-delivered_minutes>=0 then 1 else 0 end) as on_time_orders
from zippto_orders
where date>="2026-09-28" and status="DELIVERED" group by hour_band
)select hour_band,round((on_time_orders*100/total_orders),2)
from on_time_orders group by hour_band;

-- 6. Contribution margin per delivered order by time band since launch.
-- Night-store costs cover every night-enabled store-night, including nights with no orders.
WITH order_margin AS (
    SELECT hour_band AS time_band, contribution_before_store_cost
    FROM zippto_orders
    WHERE status = 'DELIVERED'
      AND created_at >= '2026-09-28 00:00:00'
),
store_cost AS (
    SELECT
        COUNT(*) * @night_store_cost_per_store_night
            * GREATEST(
                DATEDIFF(
                    (SELECT MAX(DATE(created_at)) FROM zippto_orders),
                    '2026-09-28'
                ) + 1,
                0
            ) AS total_night_store_cost
    FROM zippto_stores
    WHERE night_enabled = 1
)
SELECT
    m.time_band,
    COUNT(*) AS delivered_orders,
    ROUND(
        (
            SUM(m.contribution_before_store_cost)
            - CASE WHEN m.time_band = 'night' THEN MAX(s.total_night_store_cost) ELSE 0 END
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS contribution_margin_per_order
FROM order_margin AS m
CROSS JOIN store_cost AS s
GROUP BY m.time_band
ORDER BY m.time_band;

-- 7. City with the lowest contribution margin per night order since launch.
WITH night_margin AS (
    SELECT
        city,
        store_id,
        contribution_before_store_cost
    FROM zippto_orders
    WHERE status = 'DELIVERED'
      AND created_at >= '2026-09-28 00:00:00'
      AND hour_band = 'night'
),
coverage AS (
    SELECT GREATEST(
        DATEDIFF(
            (SELECT MAX(DATE(created_at)) FROM zippto_orders),
            '2026-09-28'
        ) + 1,
        0
    ) AS calendar_nights
),
city_margin AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(contribution_before_store_cost) AS contribution_before_store_cost
    FROM night_margin
    GROUP BY city
),
city_store_count AS (
    SELECT city, COUNT(*) AS night_enabled_stores
    FROM zippto_stores
    WHERE night_enabled = 1
    GROUP BY city
)
SELECT
    m.city,
    m.night_orders,
    ROUND(
        (
            m.contribution_before_store_cost
            - COALESCE(s.night_enabled_stores, 0) * cov.calendar_nights
                * @night_store_cost_per_store_night
        ) / NULLIF(m.night_orders, 0),
        2
    ) AS contribution_margin_per_night_order
FROM city_margin AS m
LEFT JOIN city_store_count AS s ON s.city = m.city
CROSS JOIN coverage AS cov
ORDER BY contribution_margin_per_night_order ASC
LIMIT 1;

-- 8. Night repeat rate since launch: customers with 2+ night orders / customers with any.
WITH night_orders_per_customer AS (
    SELECT customer_id, COUNT(DISTINCT order_id) AS night_order_count
    FROM zippto_orders
    WHERE status = 'DELIVERED'
      AND created_at >= '2026-09-28 00:00:00'
      AND hour_band = 'night'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS customers_with_night_order,
    SUM(night_order_count >= 2) AS repeat_night_customers,
    ROUND(100.0 * SUM(night_order_count >= 2) / NULLIF(COUNT(*), 0), 2) AS night_repeat_rate_pct
FROM night_orders_per_customer;

-- 9. Refunded GMV as a percentage of GMV for night and day since launch.
SELECT
    hour_band AS time_band,
    SUM(gmv) AS gross_gmv,
    SUM(ABS(gmv_refund)) AS refunded_gmv,
    ROUND(
        100.0 * SUM(ABS(gmv_refund)) / NULLIF(SUM(gmv), 0),
        2
    ) AS refund_rate_pct
FROM zippto_orders
WHERE status = 'DELIVERED'
  AND created_at >= '2026-09-28 00:00:00'
GROUP BY time_band
ORDER BY time_band;

-- 10. Extra non-test rows removed for duplicate order IDs, after exact-row deduplication.
WITH non_test_distinct AS (
    SELECT DISTINCT *
    FROM zippto_raw_orders
    WHERE is_test = 0
      AND order_id IS NOT NULL
)
SELECT COALESCE(SUM(duplicate_count - 1), 0) AS duplicate_order_rows_removed
FROM (
    SELECT COUNT(*) AS duplicate_count
    FROM non_test_distinct
    GROUP BY order_id
    HAVING COUNT(*) > 1
) AS duplicate_groups;

-- 11. Raw rows whose timestamp is explicitly stamped in UTC (ends in Z).
SELECT COUNT(*) AS raw_utc_timestamp_rows
FROM zippto_raw_orders
WHERE created_at LIKE '%Z';

-- 12. Night orders per assigned user by experiment group and free-delivery lift.
WITH assignments AS (
    SELECT customer_id, experiment_group
    FROM zippto_experiment_assignment
    WHERE assigned_at >= '2026-09-28'
),
group_metrics AS (
    SELECT
        a.experiment_group,
        COUNT(DISTINCT a.customer_id) AS assigned_users,
        COUNT(DISTINCT o.order_id) AS night_orders
    FROM assignments AS a
    LEFT JOIN zippto_orders AS o
        ON o.customer_id = a.customer_id
       AND o.status = 'DELIVERED'
       AND o.created_at >= '2026-09-28 00:00:00'
       AND o.hour_band = 'night'
    GROUP BY a.experiment_group
),
rates AS (
    SELECT
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN assigned_users END) AS free_users,
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders END) AS free_orders,
        MAX(CASE WHEN experiment_group = 'control' THEN assigned_users END) AS control_users,
        MAX(CASE WHEN experiment_group = 'control' THEN night_orders END) AS control_orders
    FROM group_metrics
)
SELECT
    free_users AS free_delivery_assigned_users,
    free_orders AS free_delivery_night_orders,
    ROUND(free_orders / NULLIF(free_users, 0), 4) AS free_delivery_orders_per_user,
    control_users AS control_assigned_users,
    control_orders AS control_night_orders,
    ROUND(control_orders / NULLIF(control_users, 0), 4) AS control_orders_per_user,
    ROUND(
        100.0 * (
            (free_orders / NULLIF(free_users, 0))
            / NULLIF(control_orders / NULLIF(control_users, 0), 0) - 1
        ),
        2
    ) AS free_delivery_lift_pct
FROM rates;
