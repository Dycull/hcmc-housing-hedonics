-- Đối chiếu với số dòng CSV và kiểm tra số cặp bằng số dòng View.
SELECT (SELECT count(*) FROM public.properties) AS properties,
       (SELECT count(*) FROM public.amenities) AS amenities,
       (SELECT count(*) FROM public.property_amenity_distances) AS distances,
       (SELECT count(*) FROM public.v_property_amenity_details) AS view_rows;

-- Các kiểm tra trùng dưới đây cần trả về tập rỗng.
SELECT property_id, count(*) FROM public.properties
GROUP BY property_id HAVING count(*) > 1;

SELECT amenity_id, count(*) FROM public.amenities
GROUP BY amenity_id HAVING count(*) > 1;

SELECT osm_type, osm_id, count(*) FROM public.amenities
GROUP BY osm_type, osm_id HAVING count(*) > 1;

SELECT property_id, amenity_id, count(*) FROM public.property_amenity_distances
GROUP BY property_id, amenity_id HAVING count(*) > 1;

-- Đếm riêng từng loại lỗi và thống kê khoảng cách theo mét.
SELECT count(*) FILTER (WHERE p.property_id IS NULL) AS orphan_properties,
       count(*) FILTER (WHERE a.amenity_id IS NULL) AS orphan_amenities,
       count(*) FILTER (WHERE d.khoang_cach_m IS NULL) AS missing_m,
       count(*) FILTER (WHERE d.khoang_cach_m NOT BETWEEN 0 AND 5000) AS invalid_m,
       min(d.khoang_cach_m) AS min_m, max(d.khoang_cach_m) AS max_m,
       avg(d.khoang_cach_m) AS avg_m
FROM public.property_amenity_distances d
LEFT JOIN public.properties p USING (property_id)
LEFT JOIN public.amenities a USING (amenity_id);

-- Không có cặp trong vùng có thể là kết quả hợp lệ.
SELECT count(*) AS properties_without_amenities
FROM public.properties p
WHERE NOT EXISTS (
    SELECT 1 FROM public.property_amenity_distances d
    WHERE d.property_id = p.property_id
);

SELECT loai_hinh, count(*) FROM public.properties GROUP BY loai_hinh ORDER BY 2 DESC;
SELECT loai, count(*) FROM public.amenities GROUP BY loai ORDER BY 2 DESC;

SELECT relname, pg_size_pretty(pg_table_size(oid)) AS table_size,
       pg_size_pretty(pg_indexes_size(oid)) AS indexes_size,
       pg_size_pretty(pg_total_relation_size(oid)) AS total_size
FROM pg_class
WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
  AND relname IN ('properties', 'amenities', 'property_amenity_distances')
ORDER BY relname;

SELECT relname, indexrelname, pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE schemaname = 'public'
  AND relname IN ('properties', 'amenities', 'property_amenity_distances')
ORDER BY relname, indexrelname;
