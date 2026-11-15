# ADAS Radar ECU (STM32 Firmware)

Repository này chứa mã nguồn nhúng cốt lõi (core firmware) cho Hệ thống Radar Siêu âm ADAS, được phát triển trên nền tảng vi điều khiển STM32. Kiến trúc hệ thống tuân thủ nghiêm ngặt nguyên lý **Zero-HAL** tại Tầng Ứng dụng (Application Layer), tách biệt hoàn toàn logic nghiệp vụ (business logic) khỏi các phụ thuộc vào phần cứng (chuẩn kiến trúc Lite-AUTOSAR).

## Các Tính Năng Kỹ Thuật Cốt Lõi (Core Technical Features)

* **Lọc Kalman 1D & Hợp Thể Cảm Biến (Sensor Fusion):** Áp dụng thuật toán giảm nhiễu toán học và nội suy không gian để tạo ra các "mắt cảm biến ảo" (virtual sensors), triệt tiêu hoàn toàn điểm mù vật lý của xe.

* **Chẩn Đoán Chuẩn Automotive (UDS & CanTp):** Tích hợp đầy đủ Transport Protocol (ISO 15765-2) hỗ trợ phân mảnh (Multi-frame) và Diagnostic Communication Manager (ISO 14229) để xử lý các dịch vụ đọc/ghi dữ liệu, cấu hình Session và Reset.

* **Quản Lý Lỗi & Lưu Trữ NvM (DEM):** Máy trạng thái quản lý vòng đời mã lỗi (DTC), Debounce, tự động xóa lỗi cũ (Aging), và lưu trữ an toàn Dữ liệu đóng băng (Freeze Frame Snapshot) xuống EEPROM AT24C02 qua chuẩn I2C.

* **Bộ Đệm Hysteresis Phần Mềm:** Thuật toán khử rung (debouncing) cao cấp cho ngõ vào Rotary Encoder, biến đổi các xung tick cơ học có độ nhiễu cao thành trạng thái hộp số P-R-N-D ổn định, chống kẹt số.

* **Giao Tiếp Bất Đồng Bộ (DMA & RTOS):** Gửi log `$RADAR` NMEA qua UART và trạng thái xe qua mạng CAN1 hoàn toàn theo cơ chế Non-blocking (dùng DMA và Interrupt), được điều phối an toàn và nhịp nhàng dưới sự quản lý của hệ điều hành FreeRTOS.

## Tài Liệu Kỹ Thuật (Technical Documentation)

Đi sâu vào chi tiết kỹ thuật và tư duy thiết kế kiến trúc hệ thống qua các tài liệu sau:

1. **[Cấu trúc Phân tầng Kiến trúc (Architecture Layers)](Docs/01_Architecture_Layers.md)** - Chi tiết về cấu trúc thư mục Lite-AUTOSAR và trách nhiệm của từng module/tầng.

2. **[Mô hình Luồng Dữ liệu (System Data Flow Model)](Docs/02_System_Data_Flow.md)** - Trực quan hóa đường ống dữ liệu xuyên suốt từ ngắt phần cứng (dưới cùng) lên đến AppL (trên cùng).

3. **[Cơ chế Xử lý Ngắt (Interrupt Handling Sequence)](Docs/03_Interrupt_Handling_Sequence.md)** - Giải thích kỹ thuật dùng Con trỏ hàm (Function Pointer) và RTOS Queue để tách biệt tầng MCAL và EAL trong các sự kiện thời gian thực.

## Môi Trường Phát Triển (Environment)

* **Vi điều khiển (MCU):** STM32 Nucleo-F446RE (ARM Cortex-M4).

* **Hệ điều hành (Scheduler):** FreeRTOS (CMSIS-RTOS V2) với quản lý Mutex, Queue và các Tác vụ định kỳ (25ms/50ms).

* **Công cụ biên dịch (Toolchain):** STM32CubeIDE / GCC (ARM Toolchain).