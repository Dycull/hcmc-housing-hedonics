-- EDA 01: Độ phủ 8 nhóm tiện ích theo các ngưỡng bán kính (tổng hợp đúng 1 dòng / property_id trước)
-- Đảm bảo dùng LEFT JOIN về `properties` và giữ NULL cho khoảng cách gần nhất khi không có tiện ích trong 5 km.

WITH per_prop_cat AS (
    SELECT
        d.property_id,
        a.loai,
        MIN(d.khoang_cach_m) AS min_dist_m,
        COUNT(*) FILTER (WHERE d.khoang_cach_m <= 200)  AS cnt_200m,
        COUNT(*) FILTER (WHERE d.khoang_cach_m <= 500)  AS cnt_500m,
        COUNT(*) FILTER (WHERE d.khoang_cach_m <= 1000) AS cnt_1000m,
        COUNT(*) FILTER (WHERE d.khoang_cach_m <= 2000) AS cnt_2000m,
        COUNT(*) AS cnt_5000m
    FROM public.property_amenity_distances AS d
    JOIN public.amenities AS a USING (amenity_id)
    GROUP BY d.property_id, a.loai
),
cats AS (
    SELECT DISTINCT loai FROM public.amenities
)
SELECT
    c.loai,
    COUNT(p.property_id) AS total_properties,
    ROUND(100.0 * COUNT(*) FILTER (WHERE COALESCE(x.cnt_200m, 0) > 0)  / COUNT(p.property_id), 1) AS pct_within_200m,
    ROUND(100.0 * COUNT(*) FILTER (WHERE COALESCE(x.cnt_500m, 0) > 0)  / COUNT(p.property_id), 1) AS pct_within_500m,
    ROUND(100.0 * COUNT(*) FILTER (WHERE COALESCE(x.cnt_1000m, 0) > 0) / COUNT(p.property_id), 1) AS pct_within_1000m,
    ROUND(100.0 * COUNT(*) FILTER (WHERE COALESCE(x.cnt_2000m, 0) > 0) / COUNT(p.property_id), 1) AS pct_within_2000m,
    ROUND(100.0 * COUNT(x.min_dist_m) / COUNT(p.property_id), 1) AS pct_within_5000m,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY x.min_dist_m)::numeric, 1) AS median_min_dist_m,
    ROUND(AVG(COALESCE(x.cnt_500m, 0))::numeric, 2)  AS avg_cnt_500m,
    ROUND(AVG(COALESCE(x.cnt_1000m, 0))::numeric, 2) AS avg_cnt_1000m
FROM public.properties AS p
CROSS JOIN cats AS c
LEFT JOIN per_prop_cat AS x
       ON p.property_id = x.property_id
      AND c.loai = x.loai
GROUP BY c.loai
ORDER BY pct_within_500m DESC;
