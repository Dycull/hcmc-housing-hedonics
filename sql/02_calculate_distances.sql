-- Dùng sau khi nạp hai bảng nguồn. Haversine tính theo mét trên mặt cầu.
-- Lọc sơ bộ theo độ rồi xét bán kính trên giá trị chưa làm tròn.
-- Nếu đổi GPS, cần loại các cặp cũ liên quan trong cùng giao dịch trước khi
-- tính lại. ON CONFLICT không loại được cặp đã dịch ra ngoài 5 km.
WITH ung_vien AS (
    SELECT p.property_id, a.amenity_id,
           power(sin(radians(a.vi_do - p.vi_do) / 2), 2)
           + cos(radians(p.vi_do)) * cos(radians(a.vi_do))
           * power(sin(radians(a.kinh_do - p.kinh_do) / 2), 2) AS h
    FROM public.properties p
    JOIN public.amenities a
      ON abs(a.vi_do - p.vi_do) <= 0.05
     AND (abs(a.kinh_do - p.kinh_do) <= 0.05
         OR abs(p.vi_do) > 20 OR abs(a.vi_do) > 20
         OR p.kinh_do < 0 OR a.kinh_do < 0)
), kc AS (
    SELECT property_id, amenity_id,
           2.0 * 6371000::double precision
           * asin(sqrt(least(1.0, greatest(0.0, h)))) AS met
    FROM ung_vien
)
INSERT INTO public.property_amenity_distances (property_id, amenity_id, khoang_cach_m)
SELECT property_id, amenity_id, met FROM kc
WHERE met BETWEEN 0 AND 5000
ON CONFLICT (property_id, amenity_id) DO NOTHING;
