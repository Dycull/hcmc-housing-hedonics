-- PostgreSQL 15 trở lên. Chạy một lần trong database mới.
BEGIN;

CREATE TABLE public.properties (
    property_id text PRIMARY KEY,
    dia_chi text NOT NULL,
    vi_do double precision NOT NULL CHECK (vi_do BETWEEN -90 AND 90),
    kinh_do double precision NOT NULL CHECK (kinh_do BETWEEN -180 AND 180),
    tong_gia numeric NOT NULL CHECK (tong_gia > 0),
    tien_m2 numeric NOT NULL CHECK (tien_m2 > 0),
    loai_hinh text NOT NULL,
    so_phong_ngu integer,
    so_phong_tam integer,
    so_tang integer,
    dien_tich numeric NOT NULL CHECK (dien_tich > 0)
);

CREATE TABLE public.amenities (
    amenity_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    osm_id bigint NOT NULL,
    osm_type text,
    loai text NOT NULL,
    ten text,
    vi_do double precision NOT NULL CHECK (vi_do BETWEEN -90 AND 90),
    kinh_do double precision NOT NULL CHECK (kinh_do BETWEEN -180 AND 180),
    kieu_hinh_hoc text,
    loai_osm text,
    quan_huyen_cu text,
    UNIQUE NULLS NOT DISTINCT (osm_type, osm_id)
);

CREATE TABLE public.property_amenity_distances (
    property_id text NOT NULL REFERENCES public.properties(property_id),
    amenity_id bigint NOT NULL REFERENCES public.amenities(amenity_id),
    khoang_cach_m double precision NOT NULL CHECK (khoang_cach_m BETWEEN 0 AND 5000),
    PRIMARY KEY (property_id, amenity_id)
);

COMMIT;
