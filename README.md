# Hệ Thống Radar Siêu Âm ADAS Dạng Module (Modular ADAS Ultrasonic Radar System)

Dự án này là một minh chứng (showcase) về kỹ thuật lập trình nhúng Full-stack. Kho lưu trữ này trình bày cách tiếp cận cấp độ sản xuất (production-grade) để xây dựng một Hệ thống Hỗ trợ Người lái Tiên tiến (ADAS), kết nối một ECU STM32 mang phong cách AUTOSAR chạy FreeRTOS với bộ Công Cụ Gateway/Chẩn Đoán bằng Python và một Dashboard Qt6 hiệu năng cao trên máy tính.

Triết lý cốt lõi của dự án là **Sự Phân Tách Nghiêm Ngặt (Strict Decoupling)**: cách ly hoàn toàn các lớp trừu tượng phần cứng (Hardware Abstractions) khỏi logic toán học thuần túy trên vi điều khiển (MCU), đồng thời tách biệt việc xử lý dữ liệu CAN/UART thô khỏi khâu hiển thị giao diện đồ họa (UI Rendering) và quá trình Chẩn đoán UDS trên PC.

---

## Cấu Hình Hệ Thống & Luồng Dữ Liệu (System Topology & Data Flow)

Hệ thống hoạt động theo mô hình "Smart Backend - Thin Client", giao tiếp thông qua Bus mạng CAN (chuẩn ISO 11898) và một Kiến trúc Định tuyến UDP (UDP Routing Architecture) tự thiết kế.

```text
+-------------------------+      (CAN Bus)         +-------------------------+
|     STM32 ECU (Core)    |  <==================>  | Python Hardware Gateway |
|-------------------------|  (USB-CAN / UART)      |-------------------------|
| - Lite-AUTOSAR Stack    |                        | - Mock / Real HW Router |
| - FreeRTOS RTOS         |      (UDP 5006/5007)   | - View Filter Modes     |
| - CanTp & UDS (ISO14229)|  <==================>  +-------------------------+
| - DEM (DTC / Snapshot)  |                                     ||
| - Sensor Fusion 1D      |                                     || (UDP 5005)
+-------------------------+                        +-------------------------+
                                                   |   Qt6 Dashboard (HMI)   |
                                                   |-------------------------|
                                                   | - Telemetry Rendering   |
                                                   | - 60FPS Arc Graphics    |
                                                   +-------------------------+
```

## Khám Phá Mã Nguồn (Repository Navigation)

Tài liệu kỹ thuật chi tiết, phân tích kiến trúc, và hướng dẫn biên dịch (build instructions) được đặt cục bộ bên trong từng thư mục của các phân hệ tương ứng:

### 1. Phần Cốt Lõi Nhúng (STM32 Firmware)
"Bộ Não" của hệ thống. Được viết bằng C, nổi bật với hệ điều hành đa nhiệm ưu tiên FreeRTOS (Preemptive Multitasking), tầng ứng dụng độc lập phần cứng (Zero-HAL), bộ lọc toán học thuần túy (Kalman Filter 1D), và một Ngăn xếp Chẩn đoán toàn diện (CanTp, CanNm, DCM, DEM, NvM EEPROM).
**&rarr; [Đọc Tài Liệu Kiến Trúc Firmware tại đây](STM32/README.md)**

### 2. Bộ Công Cụ Python (Gateway & UDS Tester)
"Cây Cầu" và "Bác Sĩ" của hệ thống. Một bộ ứng dụng desktop viết bằng PyQt5 đóng vai trò làm Bộ Định Tuyến UDP (Localhost UDP Router) và Máy Chẩn Đoán UDS (UDS Diagnostic Tester) hoàn chỉnh. Tích hợp tính năng hiển thị luồng dữ liệu CAN/UART động, lắp ráp đa khung (Multi-frame) ISO 15765-2, và trích xuất Dữ liệu Đóng Băng (Freeze Frame Snapshot).
**&rarr; [Đọc Hướng Dẫn Sử Dụng Bộ Công Cụ Python tại đây](Tools/README.md)**

### 3. Bảng Điều Khiển Điện Tử HMI (Qt6 / C++)
"Gương Mặt" của hệ thống. Ứng dụng desktop đa nền tảng (Cross-platform) đóng vai trò như một Cụm Đồng Hồ Kỹ Thuật Số (Instrument Cluster) thời gian thực. *(Hiện đang được tái cấu trúc để hỗ trợ luồng truyền dữ liệu thông qua kiến trúc định tuyến UDP mới).*
**&rarr; [Đọc Kiến Trúc HMI & Hướng Dẫn Biên Dịch tại đây](Qt/README.md)**

## Những Điểm Nhấn Kỹ Thuật (Engineering Highlights)
*   **Kỷ Luật Kiến Trúc:** Sự phân tách mối quan tâm (Separation of Concerns) khắt khe xuyên suốt toàn bộ các tầng (MCAL -> EAL -> CDD -> Services -> RTE -> AppL -> Tools -> UI).
*   **Chẩn Đoán Bền Bỉ:** Hiện thực hóa chuẩn ISO 14229 (UDS) và ISO 15765-2 (CAN-TP), có khả năng xử lý song song các yêu cầu đa khung (Multi-frame) và tương tác với bộ nhớ EEPROM.
*   **Truyền Thông Không Chặn (Zero-Blocking Telemetry):** Tận dụng tối đa Direct Memory Access (DMA), Hàng đợi FreeRTOS (Queues), và Socket UDP Bất đồng bộ để đảm bảo 0% CPU bị nghẽn (blockage) trong quá trình truyền dữ liệu tốc độ cao.
*   **Quản Lý Sự Cố (Fault Management):** Trình Quản Lý Sự Kiện Chẩn Đoán (DEM) hoàn chỉnh với các giải thuật chống dội (Debouncing), chu kỳ phục hồi (Aging), và cô lập lỗi nghiêm trọng (Critical Fault Isolation - ví dụ: Lỗi Cần số).

## Lộ Trình Phát Triển Tiếp Theo (Future Roadmap)
*   [ ] Tái cấu trúc Qt6 HMI để nhận telemetry qua luồng UDP thay vì đọc UART thô như trước.
*   [ ] Triển khai các dịch vụ UDS SecurityAccess (0x27) và RoutineControl (0x31) để mở khóa các vùng nhớ quan trọng (Safety-critical).
*   [ ] Hoàn thiện comment mã nguồn và tài liệu hóa cho toàn bộ ngăn xếp STM32 firmware.
