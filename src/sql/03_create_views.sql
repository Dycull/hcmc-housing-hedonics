-- Mỗi dòng là một cặp BĐS và tiện ích có trong bảng khoảng cách.
CREATE OR REPLACE VIEW public.v_property_amenity_details AS
SELECT p.property_id, p.dia_chi,
       p.vi_do AS vi_do_bds, p.kinh_do AS kinh_do_bds,
       p.tong_gia, p.tien_m2, p.loai_hinh,
       p.so_phong_ngu, p.so_phong_tam, p.so_tang, p.dien_tich,
       a.amenity_id, a.osm_id, a.osm_type,
       a.loai AS loai_tien_ich, a.ten AS ten_tien_ich,
       a.vi_do AS vi_do_tien_ich, a.kinh_do AS kinh_do_tien_ich,
       a.kieu_hinh_hoc, a.loai_osm, a.quan_huyen_cu AS quan_huyen_tien_ich,
       d.khoang_cach_m
FROM public.properties p
JOIN public.property_amenity_distances d ON p.property_id = d.property_id
JOIN public.amenities a ON d.amenity_id = a.amenity_id;
