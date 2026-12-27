-- EDA 02: Khoảng cách gần nhất và số lượng tiện ích (500 m, 1.000 m) theo 8 nhóm ở cấp 1 dòng / property_id
-- Phục vụ kiểm tra sơ bộ mối liên hệ giữa đơn giá (tien_m2) và khoảng cách tiện ích mà KHÔNG nhân bản tin rao.

WITH agg AS (
    SELECT
        d.property_id,
        MIN(d.khoang_cach_m) FILTER (WHERE a.loai = 'school')             AS min_dist_school_m,
        MIN(d.khoang_cach_m) FILTER (WHERE a.loai = 'market_supermarket') AS min_dist_market_m,
        MIN(d.khoang_cach_m) FILTER (WHERE a.loai = 'park')               AS min_dist_park_m,
        MIN(d.khoang_cach_m) FILTER (WHERE a.loai = 'hospital')           AS min_dist_hospital_m,
        MIN(d.khoang_cach_m) FILTER (WHERE a.loai = 'health_station')     AS min_dist_health_station_m,
        MIN(d.khoang_cach_m) FILTER (WHERE a.loai = 'tourism_heritage')   AS min_dist_tourism_m,
        MIN(d.khoang_cach_m) FILTER (WHERE a.loai = 'cultural_center')    AS min_dist_cultural_m,
        MIN(d.khoang_cach_m) FILTER (WHERE a.loai = 'vocational_school')  AS min_dist_vocational_m,
        COUNT(*) FILTER (WHERE a.loai = 'school'             AND d.khoang_cach_m <= 500)  AS cnt_school_500m,
        COUNT(*) FILTER (WHERE a.loai = 'market_supermarket' AND d.khoang_cach_m <= 500)  AS cnt_market_500m,
        COUNT(*) FILTER (WHERE a.loai = 'park'               AND d.khoang_cach_m <= 500)  AS cnt_park_500m,
        COUNT(*) FILTER (WHERE a.loai = 'hospital'           AND d.khoang_cach_m <= 1000) AS cnt_hospital_1000m,
        COUNT(*) FILTER (WHERE d.khoang_cach_m <= 500)  AS cnt_all_amenities_500m,
        COUNT(*) FILTER (WHERE d.khoang_cach_m <= 1000) AS cnt_all_amenities_1000m
    FROM public.property_amenity_distances AS d
    JOIN public.amenities AS a USING (amenity_id)
    GROUP BY d.property_id
)
SELECT
    p.property_id,
    p.dia_chi,
    p.vi_do,
    p.kinh_do,
    p.tong_gia,
    p.tien_m2,
    p.loai_hinh,
    p.so_phong_ngu,
    p.so_phong_tam,
    p.so_tang,
    p.dien_tich,
    agg.min_dist_school_m,
    agg.min_dist_market_m,
    agg.min_dist_park_m,
    agg.min_dist_hospital_m,
    agg.min_dist_health_station_m,
    agg.min_dist_tourism_m,
    agg.min_dist_cultural_m,
    agg.min_dist_vocational_m,
    COALESCE(agg.cnt_school_500m, 0)         AS cnt_school_500m,
    COALESCE(agg.cnt_market_500m, 0)         AS cnt_market_500m,
    COALESCE(agg.cnt_park_500m, 0)           AS cnt_park_500m,
    COALESCE(agg.cnt_hospital_1000m, 0)      AS cnt_hospital_1000m,
    COALESCE(agg.cnt_all_amenities_500m, 0)  AS cnt_all_amenities_500m,
    COALESCE(agg.cnt_all_amenities_1000m, 0) AS cnt_all_amenities_1000m
FROM public.properties AS p
LEFT JOIN agg USING (property_id);
