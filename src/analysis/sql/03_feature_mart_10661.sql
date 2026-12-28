-- Feature Mart 03: Bảng đặc trưng phẳng cấp tin rao (ĐÚNG 1 dòng / property_id = 10.661 dòng)
--
-- Quy tắc bắt buộc:
-- 1. Tổng hợp `property_amenity_distances` + `amenities` trước trong CTE rồi LEFT JOIN về `properties`.
-- 2. Giữ nguyên NULL cho khoảng cách gần nhất khi không có tiện ích trong bán kính 5 km (KHÔNG thay bằng 0).
-- 3. Tính sẵn 3 kịch bản độ nhạy [Count_Lower, Count_Pin, Count_Upper] theo sai số ghim hiệu chuẩn từ `phantichbds`:
--      - Nhà mặt tiền: e = 223 m  -> R=500m: [277, 500, 723] m  |  R=1000m: [777, 1000, 1223] m
--      - Nhà hẻm / khác: e = 273 m -> R=500m: [227, 500, 773] m  |  R=1000m: [727, 1000, 1273] m
-- 4. Bổ sung khoảng cách Haversine tới trung tâm CBD Quận 1 (Chợ Bến Thành: 10.7725, 106.6980).

WITH base_pairs AS (
    SELECT
        d.property_id,
        a.loai,
        d.khoang_cach_m,
        CASE WHEN p.loai_hinh = 'Nhà mặt tiền' THEN 223.0 ELSE 273.0 END AS err_m
    FROM public.property_amenity_distances AS d
    JOIN public.properties AS p ON d.property_id = p.property_id
    JOIN public.amenities  AS a ON d.amenity_id  = a.amenity_id
),
agg AS (
    SELECT
        property_id,

        -- 1) Khoảng cách gần nhất (m) cho 8 loại gốc + 2 nhóm gộp chuẩn hóa 6 nhóm chức năng (NULL nếu > 5.000 m)
        MIN(khoang_cach_m) FILTER (WHERE loai = 'school')             AS min_dist_school_m,
        MIN(khoang_cach_m) FILTER (WHERE loai = 'market_supermarket') AS min_dist_market_m,
        MIN(khoang_cach_m) FILTER (WHERE loai = 'park')               AS min_dist_park_m,
        MIN(khoang_cach_m) FILTER (WHERE loai = 'hospital')           AS min_dist_hospital_m,
        MIN(khoang_cach_m) FILTER (WHERE loai = 'health_station')     AS min_dist_health_station_m,
        MIN(khoang_cach_m) FILTER (WHERE loai = 'tourism_heritage')   AS min_dist_tourism_m,
        MIN(khoang_cach_m) FILTER (WHERE loai = 'cultural_center')    AS min_dist_cultural_m,
        MIN(khoang_cach_m) FILTER (WHERE loai = 'vocational_school')  AS min_dist_vocational_m,
        MIN(khoang_cach_m) FILTER (WHERE loai IN ('hospital', 'health_station'))     AS min_dist_healthcare_m,
        MIN(khoang_cach_m) FILTER (WHERE loai IN ('tourism_heritage', 'cultural_center')) AS min_dist_culture_tourism_m,

        -- 2) Kịch bản chính (Pin) ở ngưỡng 500 m
        COUNT(*) FILTER (WHERE loai = 'school'             AND khoang_cach_m <= 500)  AS cnt_school_500m,
        COUNT(*) FILTER (WHERE loai = 'market_supermarket' AND khoang_cach_m <= 500)  AS cnt_market_500m,
        COUNT(*) FILTER (WHERE loai = 'park'               AND khoang_cach_m <= 500)  AS cnt_park_500m,
        COUNT(*) FILTER (WHERE loai = 'hospital'           AND khoang_cach_m <= 500)  AS cnt_hospital_500m,
        COUNT(*) FILTER (WHERE loai = 'health_station'     AND khoang_cach_m <= 500)  AS cnt_health_station_500m,
        COUNT(*) FILTER (WHERE loai = 'tourism_heritage'   AND khoang_cach_m <= 500)  AS cnt_tourism_500m,
        COUNT(*) FILTER (WHERE loai = 'cultural_center'    AND khoang_cach_m <= 500)  AS cnt_cultural_500m,
        COUNT(*) FILTER (WHERE loai = 'vocational_school'  AND khoang_cach_m <= 500)  AS cnt_vocational_500m,
        COUNT(*) FILTER (WHERE loai IN ('hospital', 'health_station') AND khoang_cach_m <= 500) AS cnt_healthcare_500m,
        COUNT(*) FILTER (WHERE loai IN ('tourism_heritage', 'cultural_center') AND khoang_cach_m <= 500) AS cnt_culture_tourism_500m,

        -- 3) Kịch bản chính (Pin) ở ngưỡng 1.000 m
        COUNT(*) FILTER (WHERE loai = 'school'             AND khoang_cach_m <= 1000) AS cnt_school_1000m,
        COUNT(*) FILTER (WHERE loai = 'market_supermarket' AND khoang_cach_m <= 1000) AS cnt_market_1000m,
        COUNT(*) FILTER (WHERE loai = 'park'               AND khoang_cach_m <= 1000) AS cnt_park_1000m,
        COUNT(*) FILTER (WHERE loai = 'hospital'           AND khoang_cach_m <= 1000) AS cnt_hospital_1000m,
        COUNT(*) FILTER (WHERE loai = 'health_station'     AND khoang_cach_m <= 1000) AS cnt_health_station_1000m,
        COUNT(*) FILTER (WHERE loai = 'tourism_heritage'   AND khoang_cach_m <= 1000) AS cnt_tourism_1000m,
        COUNT(*) FILTER (WHERE loai = 'cultural_center'    AND khoang_cach_m <= 1000) AS cnt_cultural_1000m,
        COUNT(*) FILTER (WHERE loai = 'vocational_school'  AND khoang_cach_m <= 1000) AS cnt_vocational_1000m,
        COUNT(*) FILTER (WHERE loai IN ('hospital', 'health_station') AND khoang_cach_m <= 1000) AS cnt_healthcare_1000m,
        COUNT(*) FILTER (WHERE loai IN ('tourism_heritage', 'cultural_center') AND khoang_cach_m <= 1000) AS cnt_culture_tourism_1000m,

        -- 4) Kịch bản chính (Pin) ở ngưỡng 2.000 m (hữu ích cho nhóm tiện ích thưa)
        COUNT(*) FILTER (WHERE loai = 'park'               AND khoang_cach_m <= 2000) AS cnt_park_2000m,
        COUNT(*) FILTER (WHERE loai = 'hospital'           AND khoang_cach_m <= 2000) AS cnt_hospital_2000m,
        COUNT(*) FILTER (WHERE loai = 'health_station'     AND khoang_cach_m <= 2000) AS cnt_health_station_2000m,
        COUNT(*) FILTER (WHERE loai = 'tourism_heritage'   AND khoang_cach_m <= 2000) AS cnt_tourism_2000m,
        COUNT(*) FILTER (WHERE loai = 'cultural_center'    AND khoang_cach_m <= 2000) AS cnt_cultural_2000m,
        COUNT(*) FILTER (WHERE loai = 'vocational_school'  AND khoang_cach_m <= 2000) AS cnt_vocational_2000m,
        COUNT(*) FILTER (WHERE loai IN ('hospital', 'health_station') AND khoang_cach_m <= 2000) AS cnt_healthcare_2000m,
        COUNT(*) FILTER (WHERE loai IN ('tourism_heritage', 'cultural_center') AND khoang_cach_m <= 2000) AS cnt_culture_tourism_2000m,

        -- 5) Tổng tất cả tiện ích theo 3 bán kính
        COUNT(*) FILTER (WHERE khoang_cach_m <= 500)  AS cnt_all_500m,
        COUNT(*) FILTER (WHERE khoang_cach_m <= 1000) AS cnt_all_1000m,
        COUNT(*) FILTER (WHERE khoang_cach_m <= 2000) AS cnt_all_2000m,

        -- 6) Kịch bản độ nhạy LOWER (<= R - e) ở 500 m & 1.000 m
        COUNT(*) FILTER (WHERE loai = 'school'             AND khoang_cach_m <= 500  - err_m) AS cnt_school_500m_lower,
        COUNT(*) FILTER (WHERE loai = 'market_supermarket' AND khoang_cach_m <= 500  - err_m) AS cnt_market_500m_lower,
        COUNT(*) FILTER (WHERE loai = 'park'               AND khoang_cach_m <= 500  - err_m) AS cnt_park_500m_lower,
        COUNT(*) FILTER (WHERE loai = 'hospital'           AND khoang_cach_m <= 500  - err_m) AS cnt_hospital_500m_lower,
        COUNT(*) FILTER (WHERE loai IN ('hospital', 'health_station') AND khoang_cach_m <= 500 - err_m) AS cnt_healthcare_500m_lower,
        COUNT(*) FILTER (WHERE loai IN ('tourism_heritage', 'cultural_center') AND khoang_cach_m <= 500 - err_m) AS cnt_culture_tourism_500m_lower,
        COUNT(*) FILTER (WHERE loai = 'vocational_school'  AND khoang_cach_m <= 500  - err_m) AS cnt_vocational_500m_lower,
        COUNT(*) FILTER (WHERE loai = 'school'             AND khoang_cach_m <= 1000 - err_m) AS cnt_school_1000m_lower,
        COUNT(*) FILTER (WHERE loai = 'market_supermarket' AND khoang_cach_m <= 1000 - err_m) AS cnt_market_1000m_lower,
        COUNT(*) FILTER (WHERE loai = 'park'               AND khoang_cach_m <= 1000 - err_m) AS cnt_park_1000m_lower,
        COUNT(*) FILTER (WHERE loai = 'hospital'           AND khoang_cach_m <= 1000 - err_m) AS cnt_hospital_1000m_lower,
        COUNT(*) FILTER (WHERE loai = 'health_station'     AND khoang_cach_m <= 1000 - err_m) AS cnt_health_station_1000m_lower,
        COUNT(*) FILTER (WHERE loai = 'tourism_heritage'   AND khoang_cach_m <= 1000 - err_m) AS cnt_tourism_1000m_lower,
        COUNT(*) FILTER (WHERE loai = 'cultural_center'    AND khoang_cach_m <= 1000 - err_m) AS cnt_cultural_1000m_lower,
        COUNT(*) FILTER (WHERE loai = 'vocational_school'  AND khoang_cach_m <= 1000 - err_m) AS cnt_vocational_1000m_lower,
        COUNT(*) FILTER (WHERE loai IN ('hospital', 'health_station') AND khoang_cach_m <= 1000 - err_m) AS cnt_healthcare_1000m_lower,
        COUNT(*) FILTER (WHERE loai IN ('tourism_heritage', 'cultural_center') AND khoang_cach_m <= 1000 - err_m) AS cnt_culture_tourism_1000m_lower,

        -- 7) Kịch bản độ nhạy UPPER (<= R + e) ở 500 m & 1.000 m
        COUNT(*) FILTER (WHERE loai = 'school'             AND khoang_cach_m <= 500  + err_m) AS cnt_school_500m_upper,
        COUNT(*) FILTER (WHERE loai = 'market_supermarket' AND khoang_cach_m <= 500  + err_m) AS cnt_market_500m_upper,
        COUNT(*) FILTER (WHERE loai = 'park'               AND khoang_cach_m <= 500  + err_m) AS cnt_park_500m_upper,
        COUNT(*) FILTER (WHERE loai = 'hospital'           AND khoang_cach_m <= 500  + err_m) AS cnt_hospital_500m_upper,
        COUNT(*) FILTER (WHERE loai IN ('hospital', 'health_station') AND khoang_cach_m <= 500 + err_m) AS cnt_healthcare_500m_upper,
        COUNT(*) FILTER (WHERE loai IN ('tourism_heritage', 'cultural_center') AND khoang_cach_m <= 500 + err_m) AS cnt_culture_tourism_500m_upper,
        COUNT(*) FILTER (WHERE loai = 'vocational_school'  AND khoang_cach_m <= 500  + err_m) AS cnt_vocational_500m_upper,
        COUNT(*) FILTER (WHERE loai = 'school'             AND khoang_cach_m <= 1000 + err_m) AS cnt_school_1000m_upper,
        COUNT(*) FILTER (WHERE loai = 'market_supermarket' AND khoang_cach_m <= 1000 + err_m) AS cnt_market_1000m_upper,
        COUNT(*) FILTER (WHERE loai = 'park'               AND khoang_cach_m <= 1000 + err_m) AS cnt_park_1000m_upper,
        COUNT(*) FILTER (WHERE loai = 'hospital'           AND khoang_cach_m <= 1000 + err_m) AS cnt_hospital_1000m_upper,
        COUNT(*) FILTER (WHERE loai = 'health_station'     AND khoang_cach_m <= 1000 + err_m) AS cnt_health_station_1000m_upper,
        COUNT(*) FILTER (WHERE loai = 'tourism_heritage'   AND khoang_cach_m <= 1000 + err_m) AS cnt_tourism_1000m_upper,
        COUNT(*) FILTER (WHERE loai = 'cultural_center'    AND khoang_cach_m <= 1000 + err_m) AS cnt_cultural_1000m_upper,
        COUNT(*) FILTER (WHERE loai = 'vocational_school'  AND khoang_cach_m <= 1000 + err_m) AS cnt_vocational_1000m_upper,
        COUNT(*) FILTER (WHERE loai IN ('hospital', 'health_station') AND khoang_cach_m <= 1000 + err_m) AS cnt_healthcare_1000m_upper,
        COUNT(*) FILTER (WHERE loai IN ('tourism_heritage', 'cultural_center') AND khoang_cach_m <= 1000 + err_m) AS cnt_culture_tourism_1000m_upper
    FROM base_pairs
    GROUP BY property_id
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

    -- Khoảng cách Haversine (m) tới trung tâm CBD Quận 1 (Chợ Bến Thành: 10.7725, 106.6980)
    ROUND(
        (
            2.0 * 6371000.0 * ASIN(
                SQRT(
                    LEAST(1.0, GREATEST(0.0,
                        POWER(SIN(RADIANS(p.vi_do - 10.7725) / 2.0), 2)
                        + COS(RADIANS(10.7725)) * COS(RADIANS(p.vi_do))
                        * POWER(SIN(RADIANS(p.kinh_do - 106.6980) / 2.0), 2)
                    ))
                )
            )
        )::numeric,
        2
    ) AS dist_cbd_q1_m,

    agg.min_dist_school_m,
    agg.min_dist_market_m,
    agg.min_dist_park_m,
    agg.min_dist_hospital_m,
    agg.min_dist_health_station_m,
    agg.min_dist_tourism_m,
    agg.min_dist_cultural_m,
    agg.min_dist_vocational_m,
    agg.min_dist_healthcare_m,
    agg.min_dist_culture_tourism_m,

    COALESCE(agg.cnt_school_500m, 0)          AS cnt_school_500m,
    COALESCE(agg.cnt_market_500m, 0)          AS cnt_market_500m,
    COALESCE(agg.cnt_park_500m, 0)            AS cnt_park_500m,
    COALESCE(agg.cnt_hospital_500m, 0)        AS cnt_hospital_500m,
    COALESCE(agg.cnt_health_station_500m, 0)  AS cnt_health_station_500m,
    COALESCE(agg.cnt_tourism_500m, 0)         AS cnt_tourism_500m,
    COALESCE(agg.cnt_cultural_500m, 0)        AS cnt_cultural_500m,
    COALESCE(agg.cnt_vocational_500m, 0)      AS cnt_vocational_500m,
    COALESCE(agg.cnt_healthcare_500m, 0)      AS cnt_healthcare_500m,
    COALESCE(agg.cnt_culture_tourism_500m, 0) AS cnt_culture_tourism_500m,

    COALESCE(agg.cnt_school_1000m, 0)          AS cnt_school_1000m,
    COALESCE(agg.cnt_market_1000m, 0)          AS cnt_market_1000m,
    COALESCE(agg.cnt_park_1000m, 0)            AS cnt_park_1000m,
    COALESCE(agg.cnt_hospital_1000m, 0)        AS cnt_hospital_1000m,
    COALESCE(agg.cnt_health_station_1000m, 0)  AS cnt_health_station_1000m,
    COALESCE(agg.cnt_tourism_1000m, 0)         AS cnt_tourism_1000m,
    COALESCE(agg.cnt_cultural_1000m, 0)        AS cnt_cultural_1000m,
    COALESCE(agg.cnt_vocational_1000m, 0)      AS cnt_vocational_1000m,
    COALESCE(agg.cnt_healthcare_1000m, 0)      AS cnt_healthcare_1000m,
    COALESCE(agg.cnt_culture_tourism_1000m, 0) AS cnt_culture_tourism_1000m,

    COALESCE(agg.cnt_park_2000m, 0)            AS cnt_park_2000m,
    COALESCE(agg.cnt_hospital_2000m, 0)        AS cnt_hospital_2000m,
    COALESCE(agg.cnt_health_station_2000m, 0)  AS cnt_health_station_2000m,
    COALESCE(agg.cnt_tourism_2000m, 0)         AS cnt_tourism_2000m,
    COALESCE(agg.cnt_cultural_2000m, 0)        AS cnt_cultural_2000m,
    COALESCE(agg.cnt_vocational_2000m, 0)      AS cnt_vocational_2000m,
    COALESCE(agg.cnt_healthcare_2000m, 0)      AS cnt_healthcare_2000m,
    COALESCE(agg.cnt_culture_tourism_2000m, 0) AS cnt_culture_tourism_2000m,

    COALESCE(agg.cnt_all_500m, 0)  AS cnt_all_500m,
    COALESCE(agg.cnt_all_1000m, 0) AS cnt_all_1000m,
    COALESCE(agg.cnt_all_2000m, 0) AS cnt_all_2000m,

    COALESCE(agg.cnt_school_500m_lower, 0)           AS cnt_school_500m_lower,
    COALESCE(agg.cnt_market_500m_lower, 0)           AS cnt_market_500m_lower,
    COALESCE(agg.cnt_park_500m_lower, 0)             AS cnt_park_500m_lower,
    COALESCE(agg.cnt_hospital_500m_lower, 0)         AS cnt_hospital_500m_lower,
    COALESCE(agg.cnt_healthcare_500m_lower, 0)       AS cnt_healthcare_500m_lower,
    COALESCE(agg.cnt_culture_tourism_500m_lower, 0)  AS cnt_culture_tourism_500m_lower,
    COALESCE(agg.cnt_vocational_500m_lower, 0)       AS cnt_vocational_500m_lower,
    COALESCE(agg.cnt_school_1000m_lower, 0)          AS cnt_school_1000m_lower,
    COALESCE(agg.cnt_market_1000m_lower, 0)          AS cnt_market_1000m_lower,
    COALESCE(agg.cnt_park_1000m_lower, 0)            AS cnt_park_1000m_lower,
    COALESCE(agg.cnt_hospital_1000m_lower, 0)        AS cnt_hospital_1000m_lower,
    COALESCE(agg.cnt_health_station_1000m_lower, 0)  AS cnt_health_station_1000m_lower,
    COALESCE(agg.cnt_tourism_1000m_lower, 0)         AS cnt_tourism_1000m_lower,
    COALESCE(agg.cnt_cultural_1000m_lower, 0)        AS cnt_cultural_1000m_lower,
    COALESCE(agg.cnt_vocational_1000m_lower, 0)      AS cnt_vocational_1000m_lower,
    COALESCE(agg.cnt_healthcare_1000m_lower, 0)      AS cnt_healthcare_1000m_lower,
    COALESCE(agg.cnt_culture_tourism_1000m_lower, 0) AS cnt_culture_tourism_1000m_lower,

    COALESCE(agg.cnt_school_500m_upper, 0)           AS cnt_school_500m_upper,
    COALESCE(agg.cnt_market_500m_upper, 0)           AS cnt_market_500m_upper,
    COALESCE(agg.cnt_park_500m_upper, 0)             AS cnt_park_500m_upper,
    COALESCE(agg.cnt_hospital_500m_upper, 0)         AS cnt_hospital_500m_upper,
    COALESCE(agg.cnt_healthcare_500m_upper, 0)       AS cnt_healthcare_500m_upper,
    COALESCE(agg.cnt_culture_tourism_500m_upper, 0)  AS cnt_culture_tourism_500m_upper,
    COALESCE(agg.cnt_vocational_500m_upper, 0)       AS cnt_vocational_500m_upper,
    COALESCE(agg.cnt_school_1000m_upper, 0)          AS cnt_school_1000m_upper,
    COALESCE(agg.cnt_market_1000m_upper, 0)          AS cnt_market_1000m_upper,
    COALESCE(agg.cnt_park_1000m_upper, 0)            AS cnt_park_1000m_upper,
    COALESCE(agg.cnt_hospital_1000m_upper, 0)        AS cnt_hospital_1000m_upper,
    COALESCE(agg.cnt_health_station_1000m_upper, 0)  AS cnt_health_station_1000m_upper,
    COALESCE(agg.cnt_tourism_1000m_upper, 0)         AS cnt_tourism_1000m_upper,
    COALESCE(agg.cnt_cultural_1000m_upper, 0)        AS cnt_cultural_1000m_upper,
    COALESCE(agg.cnt_vocational_1000m_upper, 0)      AS cnt_vocational_1000m_upper,
    COALESCE(agg.cnt_healthcare_1000m_upper, 0)      AS cnt_healthcare_1000m_upper,
    COALESCE(agg.cnt_culture_tourism_1000m_upper, 0) AS cnt_culture_tourism_1000m_upper
FROM public.properties AS p
LEFT JOIN agg USING (property_id)
ORDER BY p.property_id;
