import streamlit as strl
import os
import xml.etree.ElementTree as ET
from shapely.geometry import LineString, Point
from shapely.ops import transform
from pyproj import Transformer
import simplekml

# ตั้งค่าหน้าตาของ Web App
strl.set_page_config(page_title="KML Distance Calculator", page_icon="📍", layout="centered")

strl.title("📍 KML Distance Calculator")
strl.subheader("ระบบคำนวณพิกัดตามระยะทาง (สมุทรสาคร Zone 47N)")
strl.write("อัปโหลดไฟล์ KML เพื่อคำนวณพิกัดบนเส้นทางตามระยะที่กำหนดจากจุดเริ่มต้น")

def extract_linestring_from_bytes(kml_bytes):
    try:
        root = ET.fromstring(kml_bytes)
    except Exception as e:
        return None

    # วิธีใหม่: ใช้คลีนแท็ก ค้นหาคำว่า LineString และ coordinates โดยตรงแบบไม่สน Namespace
    coordinates_elements = root.findall(".//*{http://opengis.net}LineString/{http://opengis.net}coordinates")
    
    # ทางเลือกสำรอง: หากไฟล์ KML ไม่มีรหัสอ้างอิงมาตรฐาน ให้ค้นหาแบบล้างค่าแท็กธรรมดา
    if not coordinates_elements:
        coordinates_elements = [el for el in root.iter() if el.tag.endswith('LineString')]
        if coordinates_elements:
            coordinates_elements = [el.find('.//*') for el in coordinates_elements if el.find('.//*') is not None and el.find('.//*').tag.endswith('coordinates')]

    for coord_tag in root.findall(".//*{*}LineString/{*}coordinates"):
        coord_text = coord_tag.text.strip() if coord_tag.text else ""
        if not coord_text:
            continue
        
        points = []
        for pair in coord_text.split():
            parts = pair.split(',')
            if len(parts) >= 2:
                try:
                    lon = float(parts[0])
                    lat = float(parts[1])
                    points.append((lon, lat))
                except ValueError:
                    continue
        
        if len(points) >= 2:
            return LineString(points)
    return None

# --- ส่วนรับข้อมูลจากผู้ใช้งาน (UI) ---
uploaded_file = strl.file_uploader("1. เลือกไฟล์ KML จากเครื่องหรือมือถือของคุณ", type=["kml"])

strl.write("2. กำหนดพิกัดจุดเริ่มต้น")
col1, col2 = strl.columns(2)
with col1:
    start_lat = strl.number_input("Latitude เริ่มต้น", value=13.587786, format="%.6f")
with col2:
    start_lon = strl.number_input("Longitude เริ่มต้น", value=100.101356, format="%.6f")

target_distance = strl.number_input("3. ระบุระยะทางที่ต้องการ (เมตร)", value=1500, min_value=1)

# ปุ่มกดคำนวณ
if strl.button("⚡ เริ่มคำนวณและสร้างไฟล์ KML ⚡", type="primary", use_container_width=True):
    if uploaded_file is not None:
        kml_bytes = uploaded_file.read()
        line = extract_linestring_from_bytes(kml_bytes)
        
        if line is not None:
            # ระบบพิกัดสมุทรสาคร UTM Zone 47N
            to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32647", always_xy=True)
            to_wgs84 = Transformer.from_crs("EPSG:32647", "EPSG:4326", always_xy=True)
            
            projected_line = transform(to_utm.transform, line)
            
            start_point_wgs = Point(start_lon, start_lat)
            start_point_utm = transform(to_utm.transform, start_point_wgs)
            
            start_distance_on_line = projected_line.project(start_point_utm)
            actual_target_distance = start_distance_on_line + target_distance
            
            if actual_target_distance > projected_line.length:
                remaining_dist = projected_line.length - start_distance_on_line
                strl.error(f"❌ ระยะทางเกินปลายเส้น! เส้นนี้เหลือระยะทางให้วัดต่อจากจุดเริ่มต้นที่คุณกำหนดได้อีกเพียง {remaining_dist:.2f} เมตรเท่านั้น")
            else:
                target_point_utm = projected_line.interpolate(actual_target_distance)
                lon, lat = to_wgs84.transform(target_point_utm.x, target_point_utm.y)
                
                exact_start_utm = projected_line.interpolate(start_distance_on_line)
                start_lon_on_line, start_lat_on_line = to_wgs84.transform(exact_start_utm.x, exact_start_utm.y)
                
                # สร้าง KML ในหน่วยความจำเพื่อเตรียมให้ดาวน์โหลด
                new_kml = simplekml.Kml()
                pnt_start = new_kml.newpoint(name="[Start] จุดเริ่มต้น", coords=[(start_lon_on_line, start_lat_on_line)])
                pnt_target = new_kml.newpoint(name=f"[Target] ปลายทาง {target_distance}m", coords=[(lon, lat)])
                kml_output_string = new_kml.kml()
                
                # แสดงผลพิกัดบนหน้าจอเว็บ
                strl.success("🎉 คำนวณสำเร็จ!")
                strl.info(f"📍 จุดเริ่มจริงบนเส้น: Lat {start_lat_on_line:.6f}, Lon {start_lon_on_line:.6f}")
                strl.success(f"🎯 พิกัดปลายทางที่ระยะ {target_distance} เมตร: Lat {lat:.6f}, Lon {lon:.6f}")
                
                # สร้างปุ่มสำหรับดาวน์โหลดไฟล์กลับลงเครื่อง
                strl.download_button(
                    label="💾 คลิกที่นี่เพื่อดาวน์โหลดไฟล์ผลลัพธ์ (result_point.kml)",
                    data=kml_output_string,
                    file_name="result_point.kml",
                    mime="application/vnd.google-earth.kml+xml",
                    use_container_width=True
                )
        else:
            strl.error("❌ ไม่พบข้อมูลเส้นลาก (LineString) ในไฟล์ KML นี้ กรุณาตรวจสอบไฟล์ของคุณอีกครั้ง")
    else:
        strl.warning("⚠️ กรุณาอัปโหลดไฟล์ KML ก่อนเริ่มคำนวณครับ")
